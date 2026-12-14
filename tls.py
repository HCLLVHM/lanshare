"""可选的 HTTPS 支持。

两种用法：
1. 自带证书：配置里填 ``tls_cert`` / ``tls_key``（PEM），打开 ``tls_enabled`` 即可；
2. 自签证书：装了 ``cryptography`` 时可以让 LanShare 自己生成一份
   （``python -m pip install cryptography``），否则提示手动放置证书。

自签证书浏览器会警告"不安全"，手机首次访问也需要手动信任；局域网内测足够，
但正式对外请用真实证书。
"""
import datetime
import ipaddress
import os
import socket
import ssl


def _san_names(hostname: str):
    names = ["localhost", socket.gethostname()]
    if hostname:
        names.append(hostname)
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            names.append(s.getsockname()[0])
        finally:
            s.close()
    except OSError:
        pass
    return list(dict.fromkeys(n for n in names if n))


def ensure_cert(cert_path: str, key_path: str, hostname: str = "lanshare"):
    """生成自签证书；缺 cryptography 时抛 RuntimeError 并给出说明。"""
    if os.path.exists(cert_path) and os.path.exists(key_path):
        return True
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID
    except ImportError as e:
        raise RuntimeError(
            "生成自签证书需要 cryptography：python -m pip install cryptography"
        ) from e
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, hostname),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "LanShare"),
    ])
    alt = []
    for name in _san_names(hostname):
        try:
            alt.append(x509.DNSName(name))
        except ValueError:
            try:
                alt.append(x509.IPAddress(ipaddress.ip_address(name)))
            except ValueError:
                pass
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(issuer)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=825))
            .add_extension(x509.SubjectAlternativeName(alt), critical=False)
            .sign(key, hashes.SHA256()))
    os.makedirs(os.path.dirname(os.path.abspath(cert_path)) or ".", exist_ok=True)
    with open(key_path, "wb") as f:
        f.write(key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption()))
    with open(cert_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    return True


def make_context(cert_path: str, key_path: str):
    """构造 SSLContext；证书缺失/损坏时抛 OSError，调用方负责提示。"""
    if not cert_path or not key_path:
        raise OSError("未配置证书路径")
    if not (os.path.exists(cert_path) and os.path.exists(key_path)):
        raise OSError("证书文件不存在：" + cert_path)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(cert_path, key_path)
    return ctx
