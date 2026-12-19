"""段2a。閲覧器側で HTTPS 文書を取得し、隔離検査に通った本文だけを返す。"""

import http.client
import ipaddress
import json
from pathlib import Path
import re
import socket
import ssl
import subprocess
import sys
from urllib.parse import urljoin, urlsplit
import zlib

SECONDS = 10
REDIRECTS = 5


class Rejected(Exception):
    """通信プロセスから返せる固定の理由。"""


def validate(url):
    if not url or not url.isascii() or not url.isprintable() or " " in url or "\\" in url:
        raise Rejected("URLが不正です")
    parts = urlsplit(url)
    if parts.scheme != "https":
        raise Rejected("HTTPSのみ利用できます")
    host = parts.hostname or ""
    if (parts.username is not None or parts.netloc.endswith(":") or parts.port == 0
            or not host or "%" in host):
        raise Rejected("URLが不正です")
    if ":" in host:
        # urlsplit が IPv6 の構文を検査する。角括弧の後の余分な文字も拒否する。
        if not re.fullmatch(r"\[[0-9a-fA-F:.]+\](?::[0-9]+)?", parts.netloc):
            raise Rejected("URLが不正です")
    elif not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                 for label in host.removesuffix(".").split(".")):
        raise Rejected("URLが不正です")
    return parts


def gunzip(data, limit):
    """段6c。gzip 本文を圧縮時・展開後とも limit バイトまでに限って展開する。"""
    if len(data) > limit:
        raise Rejected("圧縮された本文が64 KiBを超えています")
    body = b""
    rest = data
    # 連結された複数のメンバーは順に展開する。各メンバーの CRC と長さは zlib が検査する。
    while True:
        inflater = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            # 出力を残り上限 + 1 バイトで打ち切り、展開爆弾を全量展開しない。
            body += inflater.decompress(rest, limit + 1 - len(body))
        except zlib.error:
            raise Rejected("gzip本文が壊れています") from None
        if len(body) > limit:
            raise Rejected("展開後の本文が64 KiBを超えています")
        if not inflater.eof:
            raise Rejected("gzip本文が途中で切れています")
        rest = inflater.unused_data
        if not rest:
            return body


def check_public_ip(ip):
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if (not ip.is_global or ip.is_loopback or ip.is_link_local
            or ip.is_multicast or ip.is_unspecified or ip.is_reserved
            or (isinstance(ip, ipaddress.IPv6Address) and ip.is_site_local)):
        raise Rejected("内部IPなど公開先以外への接続を遮断しました")


def public_connect(address, timeout, source_address):
    # 全候補を接続前に検査し、再解決せずに同じ sockaddr に接続する。
    answers = socket.getaddrinfo(*address, type=socket.SOCK_STREAM)
    for _, _, _, _, target in answers:
        check_public_ip(ipaddress.ip_address(target[0]))

    error = OSError("接続先がありません")
    for family, kind, proto, _, target in answers:
        try:
            sock = socket.socket(family, kind, proto)
        except OSError as exc:
            error = exc
            continue
        try:
            sock.settimeout(timeout)
            if source_address:
                sock.bind(source_address)
            sock.connect(target)
            return sock
        except OSError as exc:
            sock.close()
            error = exc
    raise error


def request(parts, limit, *, resource=False, post=None):
    # 毎回新規接続。Cookie、認証情報、プロキシ設定を引き継がない。
    conn = http.client.HTTPSConnection(parts.hostname, parts.port, timeout=SECONDS,
                                       context=ssl.create_default_context())
    # TLS の証明書検証と Host には元のホスト名を残す。
    conn._create_connection = public_connect
    try:
        target = parts.path or "/"
        if parts.query:
            target += "?" + parts.query
        if post is None:
            conn.request("GET", target)
        else:
            conn.request("POST", target, post, {"Content-Type": "application/json"})
        with conn.getresponse() as response:
            if resource:
                # 起動資源と API は転送しない。状態の判定は親で行う。
                if response.getheader("Content-Encoding", "identity") != "identity":
                    raise Rejected("未対応の符号化")
                data = response.read(limit + 1)
                if response.length and len(data) <= limit:
                    raise Rejected("本文の受信が中断されました")
                return response.status, data
            if response.status in (301, 302, 303, 307, 308):
                locations = response.headers.get_all("Location", [])
                if len(locations) != 1 or not locations[0]:
                    raise Rejected("転送先が不正です")
                return locations[0], None
            if response.status != 200:
                raise Rejected("対応していないHTTPS応答です")
            # 段6c。文書の本文だけ gzip を受け付ける。br、deflate、複数指定などは拒否する。
            encoding = response.getheader("Content-Encoding", "identity").strip().lower()
            if encoding not in ("identity", "gzip"):
                raise Rejected("gzip以外の圧縮符号化には対応していません")
            if response.length is not None and response.length > limit:
                raise Rejected("圧縮された本文が64 KiBを超えています" if encoding == "gzip"
                               else "入力が64 KiBを超えています")
            body = response.read(limit + 1)
            if response.length:
                raise Rejected("本文の受信が中断されました")
            if encoding == "gzip":
                # 全量を受信してから展開し、失敗時は部分本文を返さない。
                body = gunzip(body, limit)
            charset = (response.headers.get_param("charset")
                       if "charset" in response.getheader("Content-Type", "").lower() else None)
            if charset is not None:
                if not isinstance(charset, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", charset):
                    raise Rejected("不正なcharsetです")
                return None, body, charset
            return None, body
    finally:
        conn.close()


def download(url, limit, transport=request):
    for hop in range(REDIRECTS + 1):
        parts = validate(url)
        location, body, *charset = transport(parts, limit)
        if location is None:
            if len(body) > limit:
                raise Rejected("入力が64 KiBを超えています")
            return url, body, *charset
        if urlsplit(location).scheme == "http":
            raise Rejected("平文HTTPへの降格を遮断しました")
        if hop == REDIRECTS:
            raise Rejected("転送が5回を超えています")
        url = urljoin(url, location)


def worker(url, limit, transport=request):
    try:
        url, body, *charset = download(url, limit, transport)
    except ssl.SSLCertVerificationError:
        return "証明書の検証に失敗しました"
    except TimeoutError:
        return "取得時間が10秒を超えました"
    except Rejected as error:
        return str(error)
    except (OSError, ValueError, http.client.HTTPException):
        return "HTTPS取得に失敗しました"
    return [url, body.hex(), *charset]


def _receive(url):
    from kagami import DISABLED, HOST, MAX_BYTES, ViewerError

    if sys.platform != HOST[0]:
        raise ViewerError(DISABLED)
    # ソケット単位の timeout だけでは DNS や少量ずつ届く応答を打ち切れない。
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-S", str(Path(__file__).resolve()), str(MAX_BYTES)],
            input=url.encode(), capture_output=True, timeout=SECONDS, env={}, cwd="/",
            check=True,
        )
    except subprocess.TimeoutExpired:
        raise ViewerError("取得時間が10秒を超えました") from None
    except (OSError, subprocess.CalledProcessError):
        raise ViewerError(DISABLED) from None
    reply = json.loads(result.stdout)
    if isinstance(reply, str):
        raise ViewerError(reply)
    return reply


def fetch(url: str) -> tuple[str, bytes]:
    from kagami import check_https_document

    final, encoded, *charset = _receive(url)
    return final, check_https_document(bytes.fromhex(encoded), *charset)


def main():
    limit = int(sys.argv[1])
    if sys.argv[2:] == ["resource"]:
        url, body = json.load(sys.stdin)
        status, data = request(validate(url), limit, resource=True,
                               post=None if body is None else bytes.fromhex(body))
        sys.stdout.buffer.write(status.to_bytes(2, "big") + data)
    else:
        print(json.dumps(worker(sys.stdin.read(), limit)))


if __name__ == "__main__":
    main()
