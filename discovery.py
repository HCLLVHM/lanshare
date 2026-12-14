"""局域网发现：UDP 广播本机 LanShare，GUI 可扫描同网段实例。"""
from __future__ import annotations

import json
import os
import socket
import threading
import time

PORT = 37021
GROUP = "239.255.42.99"
APP_ID = "lanshare"


def payload(name: str, port: int, version: str = "") -> dict:
    return {
        "app": APP_ID,
        "name": (name or socket.gethostname())[:64],
        "port": int(port),
        "version": version,
        "host": socket.gethostname(),
        "ts": int(time.time()),
    }


class Beacon(threading.Thread):
    def __init__(self, name: str, port: int, version: str = ""):
        super().__init__(daemon=True)
        self.name = name
        self.port = port
        self.version = version
        self._stop = threading.Event()

    def run(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        data = json.dumps(payload(self.name, self.port, self.version),
                          ensure_ascii=False).encode("utf-8")
        while not self._stop.is_set():
            try:
                sock.sendto(data, (GROUP, PORT))
            except OSError:
                pass
            self._stop.wait(2)
        sock.close()

    def stop(self) -> None:
        self._stop.set()


def discover(timeout: float = 3.0) -> list[dict]:
    """监听发现广播；返回去重后的实例列表。"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("", PORT))
        mreq = socket.inet_aton(GROUP) + socket.inet_aton("0.0.0.0")
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        sock.settimeout(0.4)
    except OSError:
        return []
    end = time.time() + max(0.5, timeout)
    found: dict[str, dict] = {}
    try:
        while time.time() < end:
            try:
                data, addr = sock.recvfrom(4096)
            except socket.timeout:
                continue
            try:
                info = json.loads(data.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                continue
            if not isinstance(info, dict) or info.get("app") != APP_ID:
                continue
            port = int(info.get("port") or 0)
            if not (1 <= port <= 65535):
                continue
            info["ip"] = addr[0]
            info["url"] = f"http://{addr[0]}:{port}/"
            found[f"{addr[0]}:{port}"] = info
    finally:
        sock.close()
    return sorted(found.values(), key=lambda x: x.get("name", ""))
