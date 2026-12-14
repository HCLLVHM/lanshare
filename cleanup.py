"""后台清理：临时上传目录、临时 ZIP、缩略图缓存。"""
import os
import shutil
import threading
import time


def clean_dir(path: str, max_age_seconds: float) -> int:
    if not os.path.isdir(path):
        return 0
    now = time.time()
    removed = 0
    for name in os.listdir(path):
        full = os.path.join(path, name)
        try:
            if now - os.path.getmtime(full) > max_age_seconds:
                if os.path.isdir(full):
                    shutil.rmtree(full, ignore_errors=True)
                else:
                    os.remove(full)
                removed += 1
        except OSError:
            pass
    return removed


class CleanupWorker(threading.Thread):
    _started = False
    _lock = threading.Lock()

    def __init__(self, upload_dir, zip_dir, thumb_dir,
                 interval=3600, upload_ttl=86400, zip_ttl=3600, thumb_ttl=7 * 86400):
        super().__init__(daemon=True, name="LanShareCleanup")
        self.upload_dir = upload_dir
        self.zip_dir = zip_dir
        self.thumb_dir = thumb_dir
        self.interval = interval
        self.upload_ttl = upload_ttl
        self.zip_ttl = zip_ttl
        self.thumb_ttl = thumb_ttl
        self._stop = threading.Event()

    def stop(self):
        self._stop.set()

    def run(self):
        # 启动后 10 秒先跑一次，然后按 interval 循环
        if self._stop.wait(10):
            return
        while not self._stop.is_set():
            clean_dir(self.upload_dir, self.upload_ttl)
            clean_dir(self.zip_dir, self.zip_ttl)
            clean_dir(self.thumb_dir, self.thumb_ttl)
            if self._stop.wait(self.interval):
                return

    @classmethod
    def start_once(cls, *args, **kwargs):
        with cls._lock:
            if cls._started:
                return None
            cls._started = True
            w = cls(*args, **kwargs)
            w.start()
            return w