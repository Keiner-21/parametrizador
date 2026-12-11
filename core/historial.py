"""Historial local de acciones (JSONL)."""
from __future__ import annotations

import json
from datetime import datetime

import config
from core.utils import texto

ARCHIVO = config.DATA_DIR / "historial.jsonl"


def agregar(usuario: str, accion: str, detalle: str = "", extra: dict | None = None) -> dict:
    reg = {
        "fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "usuario": texto(usuario) or "anonimo",
        "accion": texto(accion),
        "detalle": texto(detalle),
    }
    if extra:
        reg.update(extra)
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    with ARCHIVO.open("a", encoding="utf-8") as f:
        f.write(json.dumps(reg, ensure_ascii=False) + "\n")
    return reg


def cargar(limite: int = 200) -> list[dict]:
    if not ARCHIVO.exists():
        return []
    filas = []
    with ARCHIVO.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                filas.append(json.loads(line))
            except Exception:
                continue
    return list(reversed(filas[-limite:]))
