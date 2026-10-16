"""VEGA Feature #16: Visual Scanning (Phases 1-3 combined).

Phase 1: on-demand camera capture and Moondream description.
Phase 2: object/unknown-item-focused prompts.
Phase 3: opt-in continuous monitoring with lightweight scene-change detection.

Continuous monitoring is OFF by default. Call start_continuous_monitoring()
to start it and stop_continuous_monitoring() to stop it.
"""

import os
import tempfile
import threading
import time
from typing import Callable, Optional

import cv2
from ollama import Client

VISION_MODEL = "moondream"
OLLAMA_HOST = "http://localhost:11434"
OLLAMA_TIMEOUT = 180

# Monitoring defaults. Increase interval to reduce CPU usage.
DEFAULT_MONITOR_INTERVAL = 3.0
DEFAULT_CHANGE_THRESHOLD = 0.10
MIN_ANALYSIS_GAP = 8.0

client = Client(host=OLLAMA_HOST, timeout=OLLAMA_TIMEOUT)

_monitor_lock = threading.Lock()
_monitor_stop_event = threading.Event()
_monitor_thread: Optional[threading.Thread] = None
_monitoring = False


def capture_camera(camera_index=0, warmup_frames=8):
    """Capture one frame to a temporary JPEG and release the camera."""
    camera = None
    image_path = None
    try:
        camera = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
        if not camera.isOpened():
            return False, "I couldn't access the camera. Check that it isn't being used by another app."

        camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        frame = None

        for _ in range(max(0, int(warmup_frames))):
            success, frame = camera.read()
            if not success:
                time.sleep(0.05)
            else:
                time.sleep(0.03)

        success, frame = camera.read()
        if not success or frame is None:
            return False, "I couldn't capture an image from the camera."

        handle = tempfile.NamedTemporaryFile(prefix="vega_camera_", suffix=".jpg", delete=False)
        image_path = handle.name
        handle.close()

        if not cv2.imwrite(image_path, frame, [cv2.IMWRITE_JPEG_QUALITY, 90]):
            try:
                os.remove(image_path)
            except OSError:
                pass
            return False, "I couldn't save the camera frame."

        return True, image_path
    except Exception as error:
        print(f"Camera capture error: {error}")
        return False, "Camera capture failed."
    finally:
        if camera is not None:
            camera.release()


def build_vision_prompt(question):
    return f"""You are VEGA's visual scanner.
User request: {question}

Inspect only what is actually visible in the camera image.
- Identify the main visible objects; mention multiple objects separately when useful.
- If the user asks about a specific object, focus on it. If it is not visible, say so.
- If you cannot confidently identify an item, call it unknown or uncertain and describe visible traits such as shape, colour, position, or apparent material.
- Do not invent objects or infer hidden details.
- Do not claim exact brands, models, identities, text, or serial numbers unless clearly legible/visible.
- If the scene is blurry, dark, obstructed, or empty, say that identification is uncertain.
- Keep the response concise and conversational. Do not describe internal reasoning."""


def analyze_camera_image(image_path, question=None):
    """Analyze a saved camera image with the local Moondream model."""
    question = question or "Describe the main objects visible in front of the camera."
    try:
        response = client.chat(
            model=VISION_MODEL,
            messages=[{
                "role": "user",
                "content": build_vision_prompt(question),
                "images": [image_path],
            }],
        )
        answer = (response.message.content or "").strip()
        return answer or "I captured the image, but couldn't identify anything reliably."
    except Exception as error:
        print(f"Camera vision error: {error}")
        return "I captured the image, but the vision analysis failed. Check that Ollama is running and Moondream is installed."


def scan_camera(question=None, camera_index=0):
    """One-shot scan, compatible with the existing listener call."""
    image_path = None
    try:
        success, result = capture_camera(camera_index=camera_index)
        if not success:
            return result
        image_path = result
        print(f"Sending camera image to {VISION_MODEL}...")
        return analyze_camera_image(image_path, question)
    finally:
        if image_path and os.path.exists(image_path):
            try:
                os.remove(image_path)
            except OSError as error:
                print(f"Could not remove temporary camera image: {error}")


def camera_available(camera_index=0):
    """Return True if the selected camera can be opened."""
    camera = None
    try:
        camera = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
        return camera.isOpened()
    except Exception as error:
        print(f"Camera availability error: {error}")
        return False
    finally:
        if camera is not None:
            camera.release()


def _prepare_frame_for_comparison(frame):
    """Shrink and blur a frame to make cheap scene-change comparisons."""
    small = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    return cv2.GaussianBlur(gray, (5, 5), 0)


def _scene_change_score(previous, current):
    """Return normalized average absolute pixel difference in range 0..1."""
    diff = cv2.absdiff(previous, current)
    return float(diff.mean()) / 255.0


def _monitor_worker(camera_index, interval_seconds, change_threshold,
                    callback, stop_event):
    """Background worker; keeps camera open and analyzes only changed scenes."""
    global _monitoring
    camera = None
    previous_frame = None
    last_analysis_at = 0.0

    try:
        camera = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
        if not camera.isOpened():
            message = "VEGA continuous scan couldn't access the camera."
            print(message)
            if callback:
                callback(message)
            return

        camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        print("VEGA continuous environment monitoring started. Say 'stop environment monitoring' to stop it.")

        # First frame establishes a baseline; do not immediately announce it.
        success, frame = camera.read()
        if success and frame is not None:
            previous_frame = _prepare_frame_for_comparison(frame)

        while not stop_event.wait(max(0.5, float(interval_seconds))):
            success, frame = camera.read()
            if not success or frame is None:
                continue

            current_frame = _prepare_frame_for_comparison(frame)
            if previous_frame is None:
                previous_frame = current_frame
                continue

            score = _scene_change_score(previous_frame, current_frame)
            previous_frame = current_frame

            now = time.monotonic()
            if score < max(0.0, min(float(change_threshold), 1.0)):
                continue
            if now - last_analysis_at < MIN_ANALYSIS_GAP:
                continue

            last_analysis_at = now
            image_path = None
            try:
                # Save the frame that triggered the change for one model request.
                handle = tempfile.NamedTemporaryFile(prefix="vega_monitor_", suffix=".jpg", delete=False)
                image_path = handle.name
                handle.close()
                if not cv2.imwrite(image_path, frame, [cv2.IMWRITE_JPEG_QUALITY, 85]):
                    continue

                answer = analyze_camera_image(
                    image_path,
                    "A noticeable scene change was detected. Briefly describe the current visible scene and any clearly visible change. Do not guess what caused it.",
                )
                message = f"Environment update: {answer}"
                print(message)
                if callback and not stop_event.is_set():
                    try:
                        callback(message)
                    except Exception as error:
                        print(f"Environment alert callback failed: {error}")
            finally:
                if image_path and os.path.exists(image_path):
                    try:
                        os.remove(image_path)
                    except OSError as error:
                        print(f"Could not remove monitoring image: {error}")

    except Exception as error:
        print(f"Continuous monitoring error: {error}")
    finally:
        if camera is not None:
            camera.release()
        with _monitor_lock:
            _monitoring = False
        print("VEGA continuous environment monitoring stopped.")


def start_continuous_monitoring(camera_index=0,
                                interval_seconds=DEFAULT_MONITOR_INTERVAL,
                                change_threshold=DEFAULT_CHANGE_THRESHOLD,
                                callback: Optional[Callable[[str], None]] = None):
    """Start continuous monitoring in a daemon thread. Returns status text.

    callback(message) is called for scene updates. Keep the callback quick;
    if listener speech should be used, ensure it doesn't block the listener's
    main command loop.
    """
    global _monitor_thread, _monitoring
    with _monitor_lock:
        if _monitor_thread is not None and _monitor_thread.is_alive():
            return "Continuous environment monitoring is already running."
        if not camera_available(camera_index):
            return "I couldn't access the camera. Check camera permissions and close other apps using it."

        _monitor_stop_event.clear()
        _monitoring = True
        _monitor_thread = threading.Thread(
            target=_monitor_worker,
            args=(camera_index, interval_seconds, change_threshold, callback, _monitor_stop_event),
            name="VegaEnvironmentMonitor",
            daemon=True,
        )
        _monitor_thread.start()
    return "Continuous environment monitoring started. I'll report noticeable scene changes."


def stop_continuous_monitoring():
    """Request stop and wait briefly for the monitoring worker to release camera."""
    global _monitor_thread, _monitoring
    with _monitor_lock:
        thread = _monitor_thread
        if thread is None or not thread.is_alive():
            _monitoring = False
            _monitor_thread = None
            return "Continuous environment monitoring is not running."
        _monitor_stop_event.set()

    if thread is not threading.current_thread():
        thread.join(timeout=4)

    with _monitor_lock:
        if not thread.is_alive():
            _monitor_thread = None
            _monitoring = False
    return "Stopping continuous environment monitoring."


def is_monitoring():
    """Return whether the continuous monitoring worker is active."""
    with _monitor_lock:
        return bool(_monitor_thread and _monitor_thread.is_alive() and _monitoring)


if __name__ == "__main__":
    print("VEGA Visual Scanner — Phases 1, 2, and 3")
    print("1. One-time scan")
    print("2. Start continuous monitoring")
    print("3. Stop continuous monitoring")
    try:
        while True:
            choice = input("Choose 1/2/3 or q to quit: ").strip().lower()
            if choice == "1":
                print(scan_camera("Identify the main objects visible."))
            elif choice == "2":
                print(start_continuous_monitoring())
            elif choice == "3":
                print(stop_continuous_monitoring())
            elif choice in {"q", "quit", "exit"}:
                stop_continuous_monitoring()
                break
            else:
                print("Choose 1, 2, 3, or q.")
    except (KeyboardInterrupt, EOFError):
        stop_continuous_monitoring()
