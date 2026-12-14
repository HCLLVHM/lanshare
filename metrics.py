"""简单计数器 + Prometheus 文本格式。"""
import threading


class Metrics:
    def __init__(self):
        self._lock = threading.Lock()
        self.uploads_total = 0
        self.downloads_total = 0
        self.bytes_served = 0
        self.bytes_received = 0
        self.login_failures = 0
        self.requests_total = 0
        self.active_connections = 0

    def inc(self, name, n=1):
        with self._lock:
            setattr(self, name, getattr(self, name) + n)

    def snapshot(self):
        with self._lock:
            return {
                "uploads_total": self.uploads_total,
                "downloads_total": self.downloads_total,
                "bytes_served_total": self.bytes_served,
                "bytes_received_total": self.bytes_received,
                "login_failures_total": self.login_failures,
                "requests_total": self.requests_total,
                "active_connections": self.active_connections,
            }

    def prometheus(self) -> str:
        s = self.snapshot()
        lines = []
        for k, v in s.items():
            mname = f"lanshare_{k.replace('_total', '')}"
            if k.endswith("_total"):
                lines.append(f"# TYPE {mname} counter")
                lines.append(f"{mname} {v}")
            else:
                lines.append(f"# TYPE {mname} gauge")
                lines.append(f"{mname} {v}")
        return "\n".join(lines) + "\n"