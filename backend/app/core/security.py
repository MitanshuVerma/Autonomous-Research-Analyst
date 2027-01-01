"""URL safety validation defending against SSRF and unsafe redirect targets."""

import ipaddress
import socket
from collections.abc import Callable
from urllib.parse import urlsplit

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address
DNSResolver = Callable[[str], list[str]]

_BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "ip6-localhost",
        "ip6-loopback",
        "metadata.google.internal",
        "metadata.azure.internal",
    }
)


class UnsafeURLError(ValueError):
    """Raised when a URL violates SSRF or protocol safety restrictions."""


def _default_dns_resolver(hostname: str) -> list[str]:
    infos = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    return list({str(info[4][0]) for info in infos if info[4]})


def _is_forbidden_ip(ip: IPAddress) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_safe_url(
    raw_url: str,
    *,
    resolver: DNSResolver = _default_dns_resolver,
) -> str:
    """Validate that a URL is HTTP(S) and resolves strictly to public IP addresses.

    Raises UnsafeURLError for localhost, loopback, private, link-local (including
    cloud metadata IPs), multicast, reserved, credentialed, or non-HTTP(S) URLs.
    """
    if not raw_url or not isinstance(raw_url, str):
        raise UnsafeURLError("URL must be a non-empty string.")

    candidate = raw_url.strip()
    parts = urlsplit(candidate)

    scheme = parts.scheme.lower()
    if scheme not in {"http", "https"}:
        raise UnsafeURLError(f"Unsupported URL scheme '{scheme}'. Only http and https are allowed.")

    if parts.username is not None or parts.password is not None:
        raise UnsafeURLError("URLs containing embedded credentials are not allowed.")

    hostname = (parts.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise UnsafeURLError("URL must contain a valid hostname.")

    if hostname in _BLOCKED_HOSTNAMES or hostname.endswith(".localhost"):
        raise UnsafeURLError(f"Blocked internal hostname '{hostname}'.")

    # Direct IP literal check before DNS resolution.
    try:
        literal_ip = ipaddress.ip_address(hostname)
    except ValueError:
        literal_ip = None

    if literal_ip is not None:
        if _is_forbidden_ip(literal_ip):
            raise UnsafeURLError(f"Blocked non-public IP address '{literal_ip}'.")
        return candidate

    try:
        resolved_ips = resolver(hostname)
    except (socket.gaierror, OSError) as exc:
        raise UnsafeURLError(f"Could not resolve hostname '{hostname}'.") from exc

    if not resolved_ips:
        raise UnsafeURLError(f"Hostname '{hostname}' resolved to no addresses.")

    for ip_str in resolved_ips:
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError as exc:
            raise UnsafeURLError(f"Invalid resolved IP address '{ip_str}'.") from exc
        if _is_forbidden_ip(ip):
            raise UnsafeURLError(f"Hostname '{hostname}' resolves to non-public IP '{ip}'.")

    return candidate
