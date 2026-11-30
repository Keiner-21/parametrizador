"""Consulta INVIMA: CUM (medicamentos), Dispositivos Médicos y Registros Sanitarios.

Fuentes oficiales:
  - datos.gov.co (API Socrata) → CUM vigentes, vencidos, dispositivos médicos
  - Portal INVIMA oficial → enlace directo para consultas manuales
"""
from __future__ import annotations

import re
from typing import Any

import requests

import config

_BASE = "https://www.datos.gov.co/resource/{id}.json"
_TIMEOUT = 20

# ---------------------------------------------------------------------------
# URLs del portal oficial INVIMA para abrir en navegador
# ---------------------------------------------------------------------------
PORTAL_INVIMA_RS = "https://www.invima.gov.co/consulta-registros-sanitarios"
PORTAL_INVIMA_CUM = "https://www.invima.gov.co/cum-codigo-unico-de-medicamentos"
PORTAL_DATOS_GOV = "https://www.datos.gov.co"

# ---------------------------------------------------------------------------
# Datasets Socrata en datos.gov.co
# ---------------------------------------------------------------------------
DATASETS: dict[str, dict[str, str]] = {
    "CUM Vigentes": {
        "id": config.INVIMA_DATASETS.get("CUM vigentes", "i7cb-raxc"),
        "tipo": "medicamento",
        "descripcion": "Código Único de Medicamentos vigentes",
        "campo_codigo": "expediente",
        "campo_nombre": "producto",
        "campo_principio": "principioactivo",
        "campo_rs": "registrosanitario",
        "campo_estado": "estadocum",
        "campo_vencimiento": "fechavencimiento",
        "campo_titular": "titular",
        "campo_fabricante": "fabricante",
        "campo_forma": "formafarmaceutica",
        "campo_concentracion": "concentracion",
        "campo_consecutivo": "consecutivocum",
    },
    "CUM Vencidos": {
        "id": config.INVIMA_DATASETS.get("CUM vencidos", "i7cb-raxc"),
        "tipo": "medicamento",
        "descripcion": "Código Único de Medicamentos vencidos/histórico",
        "campo_codigo": "expediente",
        "campo_nombre": "producto",
        "campo_principio": "principioactivo",
        "campo_rs": "registrosanitario",
        "campo_estado": "estadocum",
        "campo_vencimiento": "fechavencimiento",
        "campo_titular": "titular",
        "campo_fabricante": "fabricante",
        "campo_forma": "formafarmaceutica",
        "campo_concentracion": "concentracion",
        "campo_consecutivo": "consecutivocum",
    },
    "Dispositivos Médicos": {
        "id": config.INVIMA_DATASETS.get("Dispositivos", "r8gb-wmi3"),
        "tipo": "dispositivo",
        "descripcion": "Registros Sanitarios de Dispositivos Médicos y Otras Tecnologías",
        "campo_codigo": "expediente",
        "campo_nombre": "nombredispositivo",
        "campo_rs": "numerors",
        "campo_estado": "estado",
        "campo_vencimiento": "fechavencimientors",
        "campo_titular": "titular",
        "campo_fabricante": "fabricante",
    },
}


# ---------------------------------------------------------------------------
# Consulta base a Socrata
# ---------------------------------------------------------------------------
def _get(dataset_id: str, params: dict) -> list[dict]:
    headers = {"X-App-Token": config.INVIMA_APP_TOKEN} if config.INVIMA_APP_TOKEN else {}
    r = requests.get(_BASE.format(id=dataset_id), params=params, headers=headers, timeout=_TIMEOUT)
    r.raise_for_status()
    return r.json()


# ---------------------------------------------------------------------------
# Normalización de CUM
# ---------------------------------------------------------------------------
def _parsear_cum(cum: str) -> tuple[str, str]:
    """Retorna (expediente, consecutivo). El consecutivo puede estar vacío."""
    cum = (cum or "").strip().upper()
    # Formatos: "19903245-2", "19903245 2", "19903245"
    m = re.match(r"^(\d+)[- ]*(\d*)$", cum)
    if m:
        return m.group(1), m.group(2)
    return cum, ""


def _url_portal_cum(expediente: str) -> str:
    return f"{PORTAL_INVIMA_CUM}?numero={expediente}"


def _url_portal_rs(rs: str) -> str:
    """Construye URL directa al portal INVIMA para un RS."""
    rs_limpio = (rs or "").strip().replace(" ", "%20")
    return f"{PORTAL_INVIMA_RS}?registro={rs_limpio}"


# ---------------------------------------------------------------------------
# Consultas principales
# ---------------------------------------------------------------------------
def consultar_cum(cum: str, incluir_vencidos: bool = False) -> list[dict]:
    """Consulta por CUM (expediente-consecutivo) en medicamentos."""
    exp, cons = _parsear_cum(cum)
    resultados: list[dict] = []

    datasets_a_usar = ["CUM Vigentes"]
    if incluir_vencidos:
        datasets_a_usar.append("CUM Vencidos")

    for nombre in datasets_a_usar:
        ds = DATASETS[nombre]
        try:
            filas = _get(ds["id"], {"expediente": exp, "$limit": 200})
        except Exception as e:  # noqa: BLE001
            resultados.append({"_fuente": nombre, "_tipo": ds["tipo"], "_error": str(e)})
            continue
        for f in filas:
            if cons and str(f.get(ds.get("campo_consecutivo", ""), "")).lstrip("0") != cons.lstrip("0"):
                continue
            f["_fuente"] = nombre
            f["_tipo"] = ds["tipo"]
            f["_url_portal"] = _url_portal_rs(f.get(ds.get("campo_rs", ""), ""))
            resultados.append(f)
    return resultados


def consultar_registro_sanitario(rs: str) -> list[dict]:
    """Busca por número de Registro Sanitario en medicamentos y dispositivos."""
    rs_limpio = (rs or "").strip().upper()
    resultados: list[dict] = []
    for nombre, ds in DATASETS.items():
        campo_rs = ds.get("campo_rs", "registrosanitario")
        try:
            rs_safe = rs_limpio.replace("'", "")
            filas = _get(ds["id"], {
                "$where": f"upper({campo_rs}) like '%{rs_safe}%'",
                "$limit": 50,
            })
        except Exception as e:  # noqa: BLE001
            resultados.append({"_fuente": nombre, "_tipo": ds["tipo"], "_error": str(e)})
            continue
        for f in filas:
            f["_fuente"] = nombre
            f["_tipo"] = ds["tipo"]
            f["_url_portal"] = _url_portal_rs(f.get(campo_rs, ""))
            resultados.append(f)
    return resultados


def buscar_texto(texto: str, limite: int = 50, solo_medicamentos: bool = False) -> list[dict]:
    """Busca por nombre de producto, principio activo o fabricante en todos los datasets."""
    t = (texto or "").upper().replace("'", "")
    resultados: list[dict] = []

    datasets_filtrados = {k: v for k, v in DATASETS.items()
                          if not solo_medicamentos or v["tipo"] == "medicamento"}

    for nombre, ds in datasets_filtrados.items():
        campo_nombre = ds.get("campo_nombre", "producto")
        campo_principio = ds.get("campo_principio", "")
        where = f"upper({campo_nombre}) like '%{t}%'"
        if campo_principio:
            where += f" OR upper({campo_principio}) like '%{t}%'"
        try:
            filas = _get(ds["id"], {"$where": where, "$limit": limite})
        except Exception as e:  # noqa: BLE001
            resultados.append({"_fuente": nombre, "_tipo": ds["tipo"], "_error": str(e)})
            continue
        for f in filas:
            f["_fuente"] = nombre
            f["_tipo"] = ds["tipo"]
            campo_rs = ds.get("campo_rs", "registrosanitario")
            f["_url_portal"] = _url_portal_rs(f.get(campo_rs, ""))
            resultados.append(f)
    return resultados


def validar_lista_cums(lista_cums: list[str]) -> list[dict]:
    """Valida una lista de CUMs y retorna su estado. Útil para validación masiva."""
    resultados = []
    for cum in lista_cums:
        cum = cum.strip()
        if not cum:
            continue
        filas = consultar_cum(cum, incluir_vencidos=True)
        ok = [f for f in filas if "_error" not in f]
        err = [f for f in filas if "_error" in f]
        if ok:
            f = ok[0]
            estado = f.get("estadocum", f.get("estado", ""))
            rs = f.get("registrosanitario", f.get("numerors", ""))
            vence = str(f.get("fechavencimiento", f.get("fechavencimientors", "")))[:10]
            titular = f.get("titular", "")
            resultados.append({
                "CUM": cum,
                "ESTADO": estado,
                "RS": rs,
                "VENCE": vence,
                "TITULAR": titular,
                "FUENTE": f["_fuente"],
                "URL_PORTAL": f.get("_url_portal", PORTAL_INVIMA_RS),
                "RESULTADO": "✅ ENCONTRADO" if estado else "⚠️ SIN ESTADO",
            })
        elif err:
            resultados.append({
                "CUM": cum,
                "ESTADO": "",
                "RS": "",
                "VENCE": "",
                "TITULAR": "",
                "FUENTE": "",
                "URL_PORTAL": PORTAL_INVIMA_RS,
                "RESULTADO": f"❌ ERROR: {err[0].get('_error', '')[:60]}",
            })
        else:
            resultados.append({
                "CUM": cum,
                "ESTADO": "",
                "RS": "",
                "VENCE": "",
                "TITULAR": "",
                "FUENTE": "",
                "URL_PORTAL": PORTAL_INVIMA_RS,
                "RESULTADO": "🔴 NO ENCONTRADO",
            })
    return resultados


# ---------------------------------------------------------------------------
# Resumen rápido (texto corto para usar en otras partes de la app)
# ---------------------------------------------------------------------------
def estado_resumido(filas: list) -> str:
    ok = [f for f in filas if "_error" not in f]
    if not ok:
        err = next((f["_error"] for f in filas if "_error" in f), "")
        return f"ERROR: {err[:80]}" if err else "NO ENCONTRADO EN BASES INVIMA"
    f = ok[0]
    estado = f.get("estadocum", f.get("estado", ""))
    rs = f.get("registrosanitario", f.get("numerors", ""))
    vence = str(f.get("fechavencimiento", f.get("fechavencimientors", "")))[:10]
    return f"{estado} | RS {rs} | Vence {vence}" if rs else estado
