"""mDNS 广播 lanshare.local。"""
import socket

try:
    from zeroconf import ServiceInfo, Zeroconf
    HAS_ZC = True
except ImportError:
    HAS_ZC = False


def resolve(name: str, port: int = 0, timeout: float = 1.2) -> bool:
    """本机能否解析 xxx.local（决定浏览器点开时用别名还是 IP）。"""
    if not name:
        return False
    old = socket.getdefaulttimeout()
    try:
        socket.setdefaulttimeout(timeout)
        socket.getaddrinfo(name, port or 80, socket.AF_INET)
        return True
    except (OSError, UnicodeError):
        return False
    finally:
        socket.setdefaulttimeout(old)


def local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class MdnsAdvertiser:
    def __init__(self, hostname: str, port: int, ip: str = ""):
        self.hostname = hostname.strip(".") or "lanshare"
        self.port = port
        self.zc = None
        self.info = None
        self.ip = ip or local_ip()

    def start(self) -> bool:
        if not HAS_ZC:
            return False
        try:
            self.zc = Zeroconf()
            addresses = [socket.inet_aton(self.ip)]
            self.info = ServiceInfo(
                type_="_http._tcp.local.",
                name=f"{self.hostname}._http._tcp.local.",
                addresses=addresses,
                port=self.port,
                server=f"{self.hostname}.local.",
                properties={"path": "/", "version": "2.0"},
            )
            self.zc.register_service(self.info)
            return True
        except Exception:
            self.stop()
            return False

    def refresh(self) -> bool:
        """网络切换后刷新广播地址；IP 未变返回 False。"""
        if not self.zc or not self.info:
            return False
        ip = local_ip()
        if not ip or ip == "127.0.0.1" or ip == self.ip:
            return False
        try:
            info = ServiceInfo(
                type_="_http._tcp.local.",
                name=f"{self.hostname}._http._tcp.local.",
                addresses=[socket.inet_aton(ip)],
                port=self.port,
                server=f"{self.hostname}.local.",
                properties={"path": "/", "version": "2.0"},
            )
            self.zc.update_service(info)
            self.info = info
            self.ip = ip
            return True
        except Exception:
            try:
                self.stop()
                return self.start()
            except Exception:
                return False

    def stop(self):
        if self.zc and self.info:
            try:
                self.zc.unregister_service(self.info)
            except Exception:
                pass
        if self.zc:
            try:
                self.zc.close()
            except Exception:
                pass
        self.zc = None
        self.info = None

    @property
    def url(self) -> str:
        return f"http://{self.hostname}.local:{self.port}/"