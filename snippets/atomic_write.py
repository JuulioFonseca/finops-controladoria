"""
Padrão sanitizado: escrita atômica de arquivos JSON e proteção contra Path Traversal.
Evita corrupção de arquivos críticos (filas, caches, configurações) em caso de queda
abrupta ou leitura concorrente.
"""

from __future__ import annotations

import json
import os
import tempfile
from typing import Any


def garantir_caminho_contido(caminho_alvo: str, base_permitida: str) -> str:
    """Garante que o caminho resolvido permaneça estritamente dentro da pasta base."""
    base_real = os.path.realpath(base_permitida)
    alvo_real = os.path.realpath(caminho_alvo)

    if os.path.commonpath([base_real, alvo_real]) != base_real:
        raise ValueError("Acesso negado: caminho fora do diretório permitido.")

    return alvo_real


def salvar_json_atomico(caminho: str, payload: Any) -> None:
    """
    Grava o JSON em um arquivo temporário no mesmo diretório e substitui o destino
    atomicamente via os.replace(), impedindo arquivos truncados/corrompidos.
    """
    caminho_abs = os.path.abspath(caminho)
    pasta = os.path.dirname(caminho_abs)
    os.makedirs(pasta, exist_ok=True)

    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=pasta)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as arquivo_tmp:
            json.dump(payload, arquivo_tmp, ensure_ascii=False, indent=2)
            arquivo_tmp.flush()
            os.fsync(arquivo_tmp.fileno())
        os.replace(tmp_path, caminho_abs)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise
