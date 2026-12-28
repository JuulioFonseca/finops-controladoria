"""
Padrão sanitizado: proteção global para aplicações Flask locais/intranet.
Cobre:
  1. Autenticação X-API-Key com comparação em tempo constante (anti-timing attack);
  2. Bloqueio de acesso remoto (LAN/VPN) sem chave válida;
  3. Proteção contra DNS Rebinding em acesso loopback;
  4. Proteção contra CSRF cross-origin em métodos de escrita.
"""

from __future__ import annotations

import hmac
import ipaddress
import logging
import os
from urllib.parse import urlparse

from flask import Flask, jsonify, request

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})


def eh_ip_loopback(ip: str | None) -> bool:
    bruto = (ip or "").strip()
    if not bruto:
        return False
    if bruto.lower() == "localhost":
        return True
    try:
        addr = ipaddress.ip_address(bruto)
        if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
            return addr.ipv4_mapped.is_loopback
        return addr.is_loopback
    except ValueError:
        return False


def extrair_hostname(host_header: str | None) -> str:
    bruto = (host_header or "").strip()
    if not bruto:
        return ""
    parsed = urlparse(f"//{bruto}")
    return (parsed.hostname or "").lower()


def autenticar_chave_api(api_key: str | None, chaves_validas: dict[str, str]) -> str | None:
    """Valida a chave em tempo constante para mitigar timing attacks."""
    if not api_key:
        return None
    chave_bytes = api_key.encode("utf-8")
    usuario_encontrado: str | None = None
    for chave_valida, usuario in chaves_validas.items():
        if hmac.compare_digest(chave_bytes, chave_valida.encode("utf-8")):
            usuario_encontrado = usuario
    return usuario_encontrado


def registrar_protecao_global(app: Flask, chaves_validas: dict[str, str]) -> None:
    @app.before_request
    def _verificar_acesso_e_csrf():
        ip = (request.remote_addr or "").strip()
        eh_local = eh_ip_loopback(ip)
        usuario = autenticar_chave_api(request.headers.get("X-API-Key"), chaves_validas)

        if not eh_local and not usuario:
            logging.warning("[SEGURANÇA] Acesso remoto sem chave bloqueado: %s %s (%s)", request.method, request.path, ip)
            return jsonify({"erro": "Acesso remoto exige autenticação via X-API-Key."}), 401

        host_req = extrair_hostname(request.host)
        if eh_local and not usuario and host_req and host_req not in LOOPBACK_HOSTS:
            logging.warning("[SEGURANÇA] Possível DNS Rebinding bloqueado: Host=%s", request.host)
            return jsonify({"erro": "Host da requisição não autorizado."}), 403

        if request.method in ("POST", "PUT", "DELETE", "PATCH") and not usuario:
            fonte = request.headers.get("Origin") or request.headers.get("Referer")
            if fonte:
                host_origem = (urlparse(fonte).hostname or "").lower()
                if host_origem and host_origem not in LOOPBACK_HOSTS and host_origem != host_req:
                    logging.warning("[SEGURANÇA] Tentativa de CSRF bloqueada: origem=%s", fonte)
                    return jsonify({"erro": "Origem da requisição não autorizada (CSRF)."}), 403

        return None
