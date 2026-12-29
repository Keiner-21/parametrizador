"""Registro de errores, trazas de depuración y reparación automática."""
from __future__ import annotations

import json
import os
import traceback
from contextlib import contextmanager
from datetime import datetime
from functools import wraps
from pathlib import Path

import config
from core.utils import texto

_ARCHIVO = Path(config.DIAGNOSTICO_ARCHIVO)
_TEXTO = Path(config.DIAGNOSTICO_TEXTO)


def _ocultar_secretos(s: str) -> str:
    for clave in ("OPENROUTER_API_KEY", "NVIDIA_API_KEY", "SOCRATA_APP_TOKEN", "ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
        val = os.getenv(clave, "").strip()
        if len(val) >= 8:
            s = s.replace(val, "***")
    return s


def registrar(origen: str = "App", error=None, contexto: dict | str | None = None,
              nivel: str = "ERROR", reparacion: str = "", traza: str = "") -> dict:
    """Guarda un evento (error o aviso) con traza completa. Nunca lanza excepción."""
    try:
        exc = error if isinstance(error, BaseException) else None
        mensaje = texto(error) if isinstance(error, BaseException) else texto(error)
        if exc is not None and not mensaje:
            mensaje = f"{type(exc).__name__}: {exc}"
        traza = traza or (traceback.format_exc() if exc is not None else "")
        if isinstance(contexto, dict):
            contexto = json.dumps(contexto, ensure_ascii=False, default=str)
        reg = {
            "id": datetime.now().strftime("%Y%m%d%H%M%S%f"),
            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "nivel": nivel,
            "origen": texto(origen) or "App",
            "mensaje": _ocultar_secretos(mensaje)[:2000],
            "contexto": _ocultar_secretos(texto(contexto))[:2000],
            "traza": _ocultar_secretos(traza)[:12000],
            "reparacion": _ocultar_secretos(texto(reparacion))[:2000],
            "estado": "REPARADO" if reparacion else "REGISTRADO",
        }
        _ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
        with _ARCHIVO.open("a", encoding="utf-8") as f:
            f.write(json.dumps(reg, ensure_ascii=False) + "\n")
        with _TEXTO.open("a", encoding="utf-8") as f:
            f.write(f"[{reg['fecha']}] {reg['nivel']} · {reg['origen']} · {reg['mensaje']}\n")
            if reg["contexto"]:
                f.write(f"  contexto: {reg['contexto']}\n")
            if reg["reparacion"]:
                f.write(f"  reparación: {reg['reparacion']}\n")
            if reg["traza"]:
                f.write(reg["traza"] + "\n")
        return reg
    except Exception:
        return {}


def cargar(limite: int = 200) -> list[dict]:
    if not _ARCHIVO.exists():
        return []
    filas = []
    try:
        with _ARCHIVO.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    filas.append(json.loads(line))
                except Exception:
                    continue
    except Exception:
        return []
    return list(reversed(filas[-limite:]))


def limpiar():
    for p in (_ARCHIVO, _TEXTO):
        try:
            if p.exists():
                p.unlink()
        except Exception:
            pass


def informe_texto(limite: int = 200) -> str:
    lineas = ["INFORME DE DIAGNÓSTICO · PARAMETRIZADOR",
              f"Generado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", ""]
    for r in cargar(limite):
        lineas.append(f"[{r.get('fecha')}] {r.get('nivel')} · {r.get('origen')} · {r.get('mensaje')}")
        if r.get("contexto"):
            lineas.append(f"  Contexto: {r['contexto']}")
        if r.get("reparacion"):
            lineas.append(f"  Reparación: {r['reparacion']}")
        if r.get("traza"):
            lineas.append(r["traza"])
        lineas.append("")
    return "\n".join(lineas)


def notificar(origen: str, error, contexto=None, reparacion: str = "") -> dict:
    """Registra y muestra el aviso en Streamlit sin detener la app."""
    reg = registrar(origen, error, contexto=contexto, reparacion=reparacion)
    try:
        import streamlit as st
        msg = f"**{origen}**: {texto(error) or type(error).__name__}"
        if reparacion:
            msg += f"\n\n🔧 Reparación aplicada: {reparacion}"
        msg += "\n\nSi persiste, revisa la pestaña **🩺 Diagnóstico** para ver la traza completa o ejecuta *Reparar automáticamente*."
        st.error(msg)
    except Exception:
        pass
    return reg


def capturar(origen: str):
    """Decorador: captura cualquier error de una sección, lo registra y avisa en la UI."""

    def deco(fn):
        @wraps(fn)
        def envuelto(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except Exception as e:  # noqa: BLE001
                notificar(origen, e, contexto={"funcion": fn.__name__})
                return None
        return envuelto
    return deco


@contextmanager
def seccion(origen: str, contexto=None):
    """Contexto que captura, registra y notifica errores de un bloque de la UI."""
    try:
        yield
    except Exception as e:  # noqa: BLE001
        notificar(origen, e, contexto=contexto)
        raise _YaNotificado() from e


class _YaNotificado(Exception):
    """Se usa internamente para cortar un bloque ya notificado."""


def intentar(fn, origen: str, reintentos: int = 2, contexto=None):
    """Ejecuta fn; si falla, registra el intento y reintenta con waiting nulo. Devuelve (valor, reparacion)."""
    reparacion = ""
    for n in range(reintentos + 1):
        try:
            return fn(), reparacion
        except Exception as e:  # noqa: BLE001
            if n == reintentos:
                registrar(origen, e, contexto=contexto, reparacion=reparacion or "Sin reparación automática disponible")
                raise
            reparacion = f"Reintento {n + 1} tras error: {texto(e)[:180]}"
            registrar(origen, e, contexto=contexto, nivel="AVISO", reparacion=reparacion)


def _reparar_directorios() -> str:
    for d in (config.DATA_DIR, config.CACHE_DIR, config.SALIDAS_DIR, config.VOLUMEN_DIR):
        d.mkdir(parents=True, exist_ok=True)
    return "Directorios de datos, caché, salidas y volumen verificados"


def _reparar_bases() -> str:
    from core import base as kb
    reparadas = []
    for clave in kb.HOJAS.values():
        p = config.CACHE_DIR / f"{clave}.parquet"
        if not p.exists():
            continue
        try:
            import pandas as pd
            pd.read_parquet(p)
        except Exception:  # noqa: BLE001
            try:
                p.unlink()
                reparadas.append(clave)
            except Exception:
                pass
    try:
        import streamlit as st
        st.cache_resource.clear()
    except Exception:
        pass
    if reparadas:
        return f"Caché dañada eliminada ({', '.join(reparadas)}); vuelve a construir las bases"
    return "Archivos de caché íntegros; memoria de la app liberada"


def _reparar_temporales() -> str:
    borrados = 0
    for carpeta in (config.VOLUMEN_DIR, config.SALIDAS_DIR):
        if not carpeta.exists():
            continue
        for p in carpeta.glob("*.part"):
            try:
                p.unlink()
                borrados += 1
            except Exception:
                pass
    return f"Archivos parciales limpiados: {borrados}"


def auto_reparar() -> list[dict]:
    """Ejecuta comprobaciones y reparaciones seguras; devuelve el detalle de cada acción."""
    acciones = []
    for nombre, fn in (("Directorios", _reparar_directorios),
                       ("Caché de bases", _reparar_bases),
                       ("Archivos temporales", _reparar_temporales)):
        try:
            detalle = fn()
            acciones.append({"accion": nombre, "estado": "OK", "detalle": detalle})
        except Exception as e:  # noqa: BLE001
            registrar("Auto-reparación", e, contexto={"accion": nombre})
            acciones.append({"accion": nombre, "estado": "ERROR", "detalle": texto(e)})
    return acciones


def reparar_archivo_anexo(archivo, fila_enc: int = 0):
    """Reintenta leer un anexo con strategy alternativas y devuelve (hojas, reparacion)."""
    from core import anexo
    errores = []
    intentos = [
        ("lectura estándar", lambda: anexo.leer_libro(archivo)),
        ("CSV latin-1", lambda: anexo.leer_csv_flexible(archivo)),
    ]
    for nombre, fn in intentos:
        try:
            hojas = fn()
            if hojas:
                return hojas, f"Archivo leído con {nombre}"
        except Exception as e:  # noqa: BLE001
            errores.append(f"{nombre}: {texto(e)[:120]}")
    raise ValueError("No se pudo leer el archivo. " + " | ".join(errores))
