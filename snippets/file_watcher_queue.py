"""
Padrão sanitizado: monitoramento seguro de pasta de fila (ex.: pasta sincronizada em nuvem).
Garante:
  1. Estabilidade do arquivo antes da leitura (evita ler arquivo em sincronização parcial);
  2. Reserva atômica (.processing) para evitar reprocessamento concorrente;
  3. Fallback de encoding (UTF-8-SIG -> Latin-1);
  4. Quarentena com timestamp (.json.error) para arquivos inválidos.
"""

from __future__ import annotations

import datetime
import json
import logging
import os
import time
from typing import Any, Callable


def arquivo_estavel(filepath: str, intervalo_seg: float = 0.4) -> bool:
    """Confirma que o arquivo não está vazio nem sendo gravado/sincronizado."""
    try:
        st1 = os.stat(filepath)
        if st1.st_size == 0:
            return False
        time.sleep(intervalo_seg)
        st2 = os.stat(filepath)
        return st1.st_size == st2.st_size and st1.st_mtime_ns == st2.st_mtime_ns
    except OSError:
        return False


def mover_para_quarentena(filepath: str) -> str:
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    base = filepath[:-11] if filepath.endswith(".processing") else os.path.splitext(filepath)[0]
    destino = f"{base}_{ts}.json.error"
    os.replace(filepath, destino)
    return destino


def ingerir_arquivo_json(
    filepath: str,
    processar_lote: Callable[[dict[str, Any]], list[str]],
) -> bool:
    """Reserva, lê, valida e despacha um arquivo de fila com tratamento de quarentena."""
    if not arquivo_estavel(filepath):
        return False

    processing_path = f"{filepath}.processing"
    try:
        os.replace(filepath, processing_path)
    except OSError:
        return False

    try:
        try:
            with open(processing_path, "r", encoding="utf-8-sig") as f:
                payload = json.load(f)
        except UnicodeDecodeError:
            with open(processing_path, "r", encoding="latin-1") as f:
                payload = json.load(f)
    except Exception as exc:
        logging.error("[Watcher] JSON inválido em '%s': %s", filepath, exc)
        mover_para_quarentena(processing_path)
        return False

    if not isinstance(payload, dict) or not isinstance(payload.get("lote"), list):
        mover_para_quarentena(processing_path)
        return False

    erros = processar_lote(payload)
    if erros:
        logging.warning("[Watcher] Lote reprovado (%d erro(s)): movido para quarentena.", len(erros))
        mover_para_quarentena(processing_path)
        return False

    os.remove(processing_path)
    return True
