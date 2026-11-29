"""Validação de URLs e restrições mínimas contra SSRF.

AVISO: resolver o hostname inicial NÃO neutraliza redirecionamentos nem URLs
aninhadas retornadas por extratores. Não exponha a aplicação publicamente sem
controle de egress de rede e autenticação no proxy.
"""
import ipaddress
import socket
from urllib.parse import urlsplit

ADULT_DOMAINS = frozenset({
    "pornhub.com", "xvideos.com", "xnxx.com", "xhamster.com", "youporn.com",
    "redtube.com", "spankbang.com", "eporner.com", "tube8.com", "tnaflix.com",
})
PLATFORMS = {
    "youtube.com": "YouTube", "youtu.be": "YouTube", "facebook.com": "Facebook",
    "fb.watch": "Facebook", "instagram.com": "Instagram", "twitter.com": "X / Twitter",
    "x.com": "X / Twitter", "tiktok.com": "TikTok", "reddit.com": "Reddit",
    "redd.it": "Reddit", "twitch.tv": "Twitch", "vimeo.com": "Vimeo",
    "dailymotion.com": "Dailymotion", "dai.ly": "Dailymotion",
    "pornhub.com": "Pornhub", "xvideos.com": "Xvideos", "xnxx.com": "XNXX",
}


def domain_matches(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def parse_host(url: str) -> str:
    if not isinstance(url, str) or len(url) > 2048 or any(ord(c) < 32 for c in url):
        raise ValueError("URL inválida ou longa demais (máximo 2048 caracteres).")
    try:
        parts = urlsplit(url.strip())
        if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
            raise ValueError("Forneça uma URL HTTP ou HTTPS válida.")
        if parts.username or parts.password:
            raise ValueError("URLs com usuário ou senha não são permitidas.")
        if parts.port is not None and parts.port not in {80, 443}:
            raise ValueError("Portas personalizadas não são permitidas.")
        return parts.hostname.rstrip(".").lower()
    except (ValueError, TypeError) as exc:
        raise ValueError(str(exc)) from exc


def validate_public_url(url: str) -> str:
    host = parse_host(url)
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".local", ".internal", ".localhost")):
        raise ValueError("Hosts locais e privados não são permitidos.")
    try:
        addresses = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ValueError("Não foi possível resolver o domínio da URL.") from exc
    if not addresses:
        raise ValueError("Domínio sem endereços disponíveis.")
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0].split("%")[0])
        if not ip.is_global:
            raise ValueError("Endereços internos ou reservados não são permitidos.")
    return host


def is_adult(host: str) -> bool:
    return any(domain_matches(host, site) for site in ADULT_DOMAINS)


def platform(host: str) -> str:
    for domain, label in PLATFORMS.items():
        if domain_matches(host, domain):
            return label
    return host
