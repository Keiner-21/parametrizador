"""Consulta de medicamentos (CUM) en los datos abiertos del INVIMA (datos.gov.co, API Socrata)."""
import requests

import config

URL = "https://www.datos.gov.co/resource/{id}.json"


def _get(dataset_id: str, params: dict) -> list:
    headers = {"X-App-Token": config.INVIMA_APP_TOKEN} if config.INVIMA_APP_TOKEN else {}
    r = requests.get(URL.format(id=dataset_id), params=params, headers=headers, timeout=30)
    r.raise_for_status()
    return r.json()


def consultar_cum(cum: str) -> list:
    """cum puede ser '19903245-2' (expediente-consecutivo) o solo el expediente '19903245'."""
    cum = (cum or "").strip()
    exp, _, cons = cum.partition("-")
    resultados = []
    for nombre, ds in config.INVIMA_DATASETS.items():
        try:
            filas = _get(ds, {"expediente": exp, "$limit": 200})
        except Exception as e:  # noqa: BLE001
            resultados.append({"_fuente": nombre, "_error": str(e)})
            continue
        for f in filas:
            if cons and str(f.get("consecutivocum", "")).lstrip("0") != cons.lstrip("0"):
                continue
            f["_fuente"] = nombre
            resultados.append(f)
    return resultados


def buscar_texto(texto: str, limite: int = 50) -> list:
    """Busca por nombre de producto o principio activo."""
    t = (texto or "").upper().replace("'", "")
    resultados = []
    for nombre, ds in config.INVIMA_DATASETS.items():
        try:
            filas = _get(ds, {"$where": f"upper(producto) like '%{t}%' OR upper(principioactivo) like '%{t}%'",
                              "$limit": limite})
        except Exception as e:  # noqa: BLE001
            resultados.append({"_fuente": nombre, "_error": str(e)})
            continue
        for f in filas:
            f["_fuente"] = nombre
            resultados.append(f)
    return resultados


def estado_resumido(filas: list) -> str:
    ok = [f for f in filas if "_error" not in f]
    if not ok:
        err = next((f["_error"] for f in filas if "_error" in f), "")
        return f"ERROR CONSULTA: {err[:80]}" if err else "NO ENCONTRADO EN CUM VIGENTES"
    f = ok[0]
    return f"{f.get('estadocum', '')} | RS {f.get('registrosanitario', '')} {f.get('estadoregistro', '')} | vence {str(f.get('fechavencimiento', ''))[:10]}"
