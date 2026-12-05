import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from brain import ask_vega
from memory import init_db, save_fact


HOST = "127.0.0.1"
PORT = 8765
init_db()


class VegaRequestHandler(BaseHTTPRequestHandler):

    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_json(204, {})

    def do_GET(self):
        if self.path.rstrip("/") == "/health":
            self.send_json(200, {"status": "ok", "assistant": "VEGA"})
            return
        self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        path = self.path.rstrip("/")
        if path not in ("/chat", "/capture-notes"):
            self.send_json(404, {"error": "Not found"})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(content_length).decode("utf-8"))

            if path == "/capture-notes":
                procedure = str(payload.get("procedure", "")).strip()
                summary = str(payload.get("summary", "")).strip()
                phase_notes = payload.get("phaseNotes", [])
                if not procedure or not summary:
                    self.send_json(400, {"error": "Procedure and summary are required"})
                    return

                note_key = f"capture:{procedure.lower()}:{payload.get('endedAt', '')}"
                note_value = json.dumps({
                    "procedure": procedure,
                    "summary": summary,
                    "phaseNotes": phase_notes,
                }, ensure_ascii=False)
                save_fact(note_key, note_value, "operating-room-capture")
                self.send_json(200, {"status": "saved", "key": note_key})
                return

            message = str(payload.get("message", "")).strip()
            context = payload.get("context", {})

            if not message:
                self.send_json(400, {"error": "Message is required"})
                return

            prompt = message
            if context:
                prompt = (
                    "Use the following InnovateX Neurova case context only when it is relevant "
                    "to the user's question. Do not invent or confirm clinical facts.\n\n"
                    f"<case_context>\n{json.dumps(context, ensure_ascii=False)}\n</case_context>\n\n"
                    f"Question: {message}"
                )

            answer = ask_vega(prompt)
            self.send_json(200, {"response": answer})

        except json.JSONDecodeError:
            self.send_json(400, {"error": "Invalid JSON"})
        except Exception as error:
            print(f"VEGA API error: {error}")
            self.send_json(500, {"error": "VEGA could not process the request"})

    def log_message(self, format, *args):
        return


if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), VegaRequestHandler)
    print(f"VEGA API listening at http://{HOST}:{PORT}")
    server.serve_forever()
