import queue

events= queue.Queue()

def notify_wake_detected():
    events.put("wake_detected")