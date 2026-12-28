"""
Padrão sanitizado: validação de endereços multi-blockchain (TRON, ETH, BTC)
e gerenciamento de cache thread-safe com TTL para snapshots de tesouraria.
"""

from __future__ import annotations

from datetime import datetime
import re
import threading
from typing import Any, Callable

PADROES_REDE: dict[str, tuple[str, str]] = {
    "TRON": (
        r"T[1-9A-HJ-NP-Za-km-z]{33}",
        "Endereço TRON inválido (esperado 'T' seguido de 33 caracteres Base58).",
    ),
    "ETH": (
        r"0x[a-fA-F0-9]{40}",
        "Endereço Ethereum inválido (esperado '0x' seguido de 40 dígitos hexadecimais).",
    ),
    "BTC": (
        r"(bc1|[13])[a-zA-HJ-NP-Z0-9]{25,60}",
        "Endereço Bitcoin inválido (formatos suportados: Legacy 1..., P2SH 3... ou Bech32 bc1...).",
    ),
}


def validar_endereco_rede(rede: str, endereco: str) -> str:
    rede_norm = rede.strip().upper()
    end_limpo = endereco.strip()
    regra = PADROES_REDE.get(rede_norm)
    if not regra:
        raise ValueError(f"Rede não suportada: {rede_norm}.")
    padrao, mensagem = regra
    if not re.fullmatch(padrao, end_limpo):
        raise ValueError(mensagem)
    return end_limpo


class SnapshotCacheTTL:
    """Cache em memória thread-safe com expiração por tempo (TTL)."""

    def __init__(self, ttl_segundos: int = 900) -> None:
        self._ttl = ttl_segundos
        self._lock = threading.Lock()
        self._dados: dict[str, Any] | None = None
        self._atualizado_em: datetime | None = None

    def obter_ou_atualizar(self, produtor: Callable[[], dict[str, Any]], forcar: bool = False) -> dict[str, Any]:
        with self._lock:
            expirado = (
                self._dados is None
                or self._atualizado_em is None
                or (datetime.now() - self._atualizado_em).total_seconds() > self._ttl
            )
            if forcar or expirado:
                self._dados = produtor()
                self._atualizado_em = datetime.now()
            return dict(self._dados)
