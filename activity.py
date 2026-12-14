"""实时活动广播（SSE）：上传/下载/分享等事件。"""
import json
import queue
import threading
import time
from collections import deque


class ActivityBus:
    def __init__(self, max_clients=16, recent=50):
        self._lock = threading.Lock()
        self._subs = set()
        self._recent = deque(maxlen=recent)
        self.max_clients = max_clients
        self._slots = threading.BoundedSemaphore(max_clients)

    def subscribe(self):
        """占用一个订阅槽；满则返回 None。"""
        if not self._slots.acquire(blocking=False):
            return None
        q = queue.Queue(maxsize=64)
        with self._lock:
            self._subs.add(q)
        return q

    def unsubscribe(self, q):
        with self._lock:
            self._subs.discard(q)
        try:
            self._slots.release()
        except ValueError:
            pass

    def publish(self, **event):
        event.setdefault("t", int(time.time()))
        with self._lock:
            self._recent.append(event)
            subs = list(self._subs)
        for q in subs:
            try:
                q.put_nowait(event)
            except queue.Full:
                pass

    def snapshot(self):
        with self._lock:
            return list(self._recent)


BUS = ActivityBus()


def format_line(event) -> bytes:
    return ("data: " + json.dumps(event, ensure_ascii=False) + "\n\n").encode()
