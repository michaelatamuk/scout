"""URL safety for manual imports, model endpoints, and open-url actions."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from .errors import Blocked

_ALLOWED_SCHEMES = {"http", "https"}
_BLOCKED_HOSTS = {"localhost", "localhost.localdomain", "metadata.google.internal"}
_BLOCKED_NETS = [
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.0.0.0/24"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("198.18.0.0/15"),
    ipaddress.ip_network("224.0.0.0/4"),
    ipaddress.ip_network("240.0.0.0/4"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
]


def _parse_ip(value: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    cleaned = value.strip().strip("[]")
    try:
        return ipaddress.ip_address(cleaned)
    except ValueError:
        pass
    # Decimal/octal integer forms (e.g. http://2130706433/).
    if cleaned.isdigit():
        try:
            return ipaddress.ip_address(int(cleaned))
        except ValueError:
            return None
    return None


def _is_public(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if address.is_private or address.is_loopback or address.is_link_local:
        return False
    if address.is_multicast or address.is_reserved or address.is_unspecified:
        return False
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        return _is_public(address.ipv4_mapped)
    return not any(address in network for network in _BLOCKED_NETS if network.version == address.version)


def assert_public_url(url: str, *, resolve: bool = True) -> str:
    parsed = urlparse(url or "")
    if parsed.scheme.lower() not in _ALLOWED_SCHEMES:
        raise Blocked("Only http and https URLs are allowed.", url=url)
    host = parsed.hostname or ""
    if not host:
        raise Blocked("URL has no host.", url=url)
    if parsed.username or parsed.password:
        raise Blocked("URLs with embedded credentials are not allowed.", url=url)
    if host.lower() in _BLOCKED_HOSTS:
        raise Blocked("Local/private hosts are not allowed.", url=url)
    literal = _parse_ip(host)
    if literal is not None:
        if not _is_public(literal):
            raise Blocked("Private, loopback, or reserved IPs are not allowed.", url=url)
        return url
    if not resolve:
        return url
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise Blocked("Could not resolve the host.", url=url, error=str(exc)) from exc
    for info in infos:
        address = _parse_ip(str(info[4][0]))
        if address is None or not _is_public(address):
            raise Blocked("The host resolves to a private or reserved address.", url=url)
    return url


def display_host(url: str) -> str:
    try:
        host = urlparse(url).hostname or ""
        return host.encode("idna").decode("ascii")
    except Exception:
        return ""
