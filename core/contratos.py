"""Consulta de contratos en la matriz de contratos activos (hoja SHEET del libro general)."""
import re
from datetime import datetime

import pandas as pd

from core.utils import texto, contratos_en_texto, limpiar_nit


def _fecha(v):
    s = texto(v)[:10]
    try:
        return datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        return None


def extraer_contratos(texto_libre: str) -> list:
    """Saca los números de contrato de cualquier texto pegado (uno por línea, con comas, 'CONTRATO No. ...')."""
    encontrados = contratos_en_texto(texto_libre or "")
    otros = [t.strip().upper() for t in re.split(r"[\n,;\t ]+", texto_libre or "")
             if re.match(r"^\d{5}[A-Z]\w+-\d{2}$", t.strip().upper())]
    return list(dict.fromkeys(encontrados + otros))


def consultar(base, contratos: list) -> pd.DataFrame:
    """Una fila por contrato con su información y si tiene otrosí."""
    c = base.contratos
    hoy = datetime.now()
    filas = []
    for num in contratos:
        m = c[c["NUMERO_CONTRATO"] == num.upper()]
        if m.empty:
            filas.append({"CONTRATO": num, "ENCONTRADO": "NO", "OBSERVACION": "No está en la matriz de contratos activos"})
            continue
        n_otrosi = pd.to_numeric(m.get("NUMERO DE OTRO SI"), errors="coerce").fillna(0)
        max_otrosi = int(n_otrosi.max()) if len(n_otrosi) else 0
        cambios = sorted({texto(x) for x in m.get("CAMBIO OTROSI", []) if texto(x) not in ("", "-", "N/A")})
        f_otrosi = sorted({texto(x)[:10] for x in m.get("FECHA INICIO OTROSI", []) if texto(x) not in ("", "-", "N/A")})
        r = m.iloc[0]
        fin = _fecha(r.get("FECHA DE PRORROGA_O_FINAL_DE_CONTRATO")) or _fecha(r.get("FECHA_FIN"))
        vigente = "SÍ" if (fin and fin >= hoy) else ("NO" if fin else "SIN FECHA")
        obs = []
        if max_otrosi:
            obs.append(f"Tiene {max_otrosi} otrosí" + (f": {', '.join(cambios)}" if cambios else ""))
            if any("ANEXO" in x.upper() or "TARIF" in x.upper() for x in cambios):
                obs.append("⚠️ Un otrosí ajustó el ANEXO TARIFARIO: usa el anexo del otrosí más reciente")
        if texto(r.get("ESTADOS")).upper() != "LEGALIZADO":
            obs.append(f"Estado: {texto(r.get('ESTADOS'))}")
        if vigente == "NO":
            obs.append("Contrato vencido según la fecha de prórroga/final")
        filas.append({
            "CONTRATO": num, "ENCONTRADO": "SÍ", "NIT": texto(r.get("NIT")), "RAZON_SOCIAL": texto(r.get("RAZON_SOCIAL")),
            "REGIMEN": texto(r.get("REGIMEN")), "MODALIDAD": texto(r.get("MODALIDAD")),
            "CONDICION_MEDICA": texto(r.get("CONDICIÓN MÉDICA")), "MUNICIPIO": texto(r.get("MUNICIPIO")),
            "FECHA_INICIO": texto(r.get("FECHA_INICIO"))[:10], "FECHA_FIN": texto(r.get("FECHA_FIN"))[:10],
            "PRORROGA_AUTOMATICA": texto(r.get("PRORROGA AUTOMATICA")),
            "FECHA_PRORROGA_O_FINAL": texto(r.get("FECHA DE PRORROGA_O_FINAL_DE_CONTRATO"))[:10],
            "VIGENTE_HOY": vigente, "ESTADO": texto(r.get("ESTADOS")),
            "TIENE_OTROSI": "SÍ" if max_otrosi else "NO", "N_OTROSI": max_otrosi,
            "FECHA_OTROSI": ", ".join(f_otrosi), "CAMBIO_OTROSI": ", ".join(cambios),
            "SUPERVISOR": texto(r.get("SUPERVISORES")), "OBSERVACION": " | ".join(obs),
        })
    return pd.DataFrame(filas)


def contratos_del_nit(base, nit: str) -> list:
    c = base.contratos
    n = limpiar_nit(nit)
    if not n:
        return []
    return c.loc[c["NIT"] == n, "NUMERO_CONTRATO"].drop_duplicates().tolist()
