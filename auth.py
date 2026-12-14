"""登录节流、令牌桶、连接数限制。

三者都是按客户端 IP 记录状态，因此都带惰性清理：长期运行时不会因为
见过大量 IP 而无限增长（NAT/随机源端口场景尤其明显）。
"""
import threading
import time

# 状态超过这个数量时做一次过期清理
_SWEEP_THRESHOLD = 1024


class LoginThrottle:
    def __init__(self, max_attempts=5, window=600, lockout=600):
        self.max_attempts = max_attempts
        self.window = window
        self.lockout = lockout
        self._state = {}
        self._lock = threading.Lock()
        self._last_sweep = time.time()

    def _sweep_locked(self, now):
        if len(self._state) < _SWEEP_THRESHOLD:
            return
        if now - self._last_sweep < 60:
            return
        self._last_sweep = now
        dead = [
            ip for ip, st in self._state.items()
            if st["lock_until"] < now and not any(
                now - t < self.window for t in st["fails"])
        ]
        for ip in dead:
            self._state.pop(ip, None)

    def is_locked(self, ip):
        with self._lock:
            st = self._state.get(ip)
            return bool(st and st["lock_until"] > time.time())

    def lock_remaining(self, ip):
        with self._lock:
            st = self._state.get(ip)
            if not st:
                return 0
            return max(0, int(st["lock_until"] - time.time()))

    def failure(self, ip):
        now = time.time()
        with self._lock:
            self._sweep_locked(now)
            st = self._state.setdefault(ip, {"fails": [], "lock_until": 0})
            st["fails"] = [t for t in st["fails"] if now - t < self.window]
            st["fails"].append(now)
            if len(st["fails"]) >= self.max_attempts:
                st["lock_until"] = now + self.lockout
                st["fails"].clear()

    def success(self, ip):
        with self._lock:
            self._state.pop(ip, None)


class RateLimiter:
    """令牌桶：允许突发，超出的部分按字节数折算成等待时间。

    旧实现把 ``last`` 设成"未来时刻"，于是后续调用的 elapsed 为负数、
    令牌被算成负数，长期限速会越来越慢；这里改为允许令牌额度为负
    （欠账），但 ``last`` 始终是当前时刻，补充速度保持准确。
    """

    def __init__(self, bytes_per_second: int):
        self.rate = bytes_per_second
        self.burst = max(bytes_per_second // 2, 64 * 1024) if bytes_per_second > 0 else 0
        self._state = {}
        self._lock = threading.Lock()
        self._last_sweep = time.time()

    def set_rate(self, bytes_per_second: int):
        """运行中调整限速（白天/夜间切换用）。"""
        bytes_per_second = max(0, int(bytes_per_second))
        with self._lock:
            if bytes_per_second == self.rate:
                return
            self.rate = bytes_per_second
            self.burst = (max(bytes_per_second // 2, 64 * 1024)
                          if bytes_per_second > 0 else 0)
            self._state.clear()

    def wait_seconds(self, ip: str, nbytes: int) -> float:
        if self.rate <= 0:
            return 0.0
        now = time.time()
        with self._lock:
            self._sweep_locked(now)
            tokens, last = self._state.get(ip, (float(self.burst), now))
            tokens = min(float(self.burst), tokens + max(0.0, now - last) * self.rate)
            tokens -= nbytes
            # 欠账最多压一个突发量，防止长时间跑飞
            if tokens < -self.burst:
                tokens = -float(self.burst)
            self._state[ip] = (tokens, now)
            return 0.0 if tokens >= 0 else -tokens / self.rate

    def _sweep_locked(self, now):
        if len(self._state) < _SWEEP_THRESHOLD:
            return
        if now - self._last_sweep < 60:
            return
        self._last_sweep = now
        # 令牌已回满且一分钟没活动的 IP 可以丢掉
        for ip, (tokens, last) in list(self._state.items()):
            if now - last > 60 and tokens >= self.burst:
                self._state.pop(ip, None)


class ConnectionLimiter:
    def __init__(self, max_per_ip: int):
        self.max_per_ip = max(1, int(max_per_ip))
        self._counts = {}
        self._lock = threading.Lock()

    def acquire(self, ip):
        with self._lock:
            if self._counts.get(ip, 0) >= self.max_per_ip:
                return False
            self._counts[ip] = self._counts.get(ip, 0) + 1
            return True

    def release(self, ip):
        with self._lock:
            n = self._counts.get(ip, 0)
            if n > 1:
                self._counts[ip] = n - 1
            else:
                self._counts.pop(ip, None)
