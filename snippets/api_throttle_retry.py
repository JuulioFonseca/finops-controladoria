"""
Padrão sanitizado: controle de taxa (throttle) por credencial usando relógio monotônico
+ cliente HTTP com connection pooling e retry progressivo em falhas transitórias (429/5xx).
"""

from __future__ import annotations

import threading
import time
from typing import Any

import requests
from requests.adapters import HTTPAdapter

_SESSAO = requests.Session()
_ADAPTER = HTTPAdapter(pool_connections=16, pool_maxsize=16)
_SESSAO.mount("https://", _ADAPTER)
_SESSAO.mount("http://", _ADAPTER)

_ULTIMA_CHAMADA: dict[str, float] = {}
_THROTTLE_LOCK = threading.Lock()


def aguardar_intervalo(chave_credencial: str, intervalo_seg: float) -> None:
    """Aplica throttling thread-safe por credencial usando time.monotonic()."""
    if intervalo_seg <= 0:
        return
    with _THROTTLE_LOCK:
        agora = time.monotonic()
        liberado_em = _ULTIMA_CHAMADA.get(chave_credencial, 0.0) + intervalo_seg
        espera = max(0.0, liberado_em - agora)
        _ULTIMA_CHAMADA[chave_credencial] = agora + espera
    if espera > 0:
        time.sleep(espera)


def get_com_retry(
    url: str,
    params: dict[str, Any] | None = None,
    timeout: int = 20,
    max_tentativas: int = 3,
) -> requests.Response:
    """Executa GET com retry progressivo para rate-limit (429) e instabilidades 5xx."""
    for tentativa in range(1, max_tentativas + 1):
        try:
            resp = _SESSAO.get(url, params=params, timeout=timeout)
            if resp.status_code in (429, 500, 502, 503, 504) and tentativa < max_tentativas:
                time.sleep(1.2 * tentativa)
                continue
            resp.raise_for_status()
            return resp
        except requests.exceptions.RequestException:
            if tentativa < max_tentativas:
                time.sleep(1.2 * tentativa)
                continue
            raise
    raise RuntimeError("Falha inesperada no ciclo de tentativas HTTP.")
