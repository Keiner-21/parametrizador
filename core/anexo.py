"""Lectura del anexo tarifario tal como lo entrega el prestador (formato libre)."""
import re
from pathlib import Path

import pandas as pd

from core.utils import texto, norm_texto, parse_pesos, norm_codigo, es_codigo

KW_COD = ("COD", "CUPS", "CUM", "SUBCOD")
KW_DESC = ("DESCRIP", "DEFINICION", "NOMBRE", "SERVICIO", "TECNOLOG", "DETALLE", "PROCEDIMIENTO", "PRODUCTO")
KW_TAR = ("TARIFA", "VALOR", "PRECIO", "TOTAL", "ACUERDO", "CONTRAT")
KW_TAR_PREFER = ("ACUERDO", "CONTRAT", "DEFINIDA", "TOTAL", "ACORDAD", "2026", "2025")
KW_TAR_EVITAR = ("GERENCIA", "PROPUESTA", "SOAT", "ISS", "REFERENCIA")


def leer_libro(archivo) -> dict:
    """Devuelve {nombre_hoja: DataFrame crudo sin encabezado}."""
    nombre = getattr(archivo, "name", str(archivo))
    motor = "xlrd" if str(nombre).lower().endswith(".xls") else None
    if str(nombre).lower().endswith(".csv"):
        return {"CSV": pd.read_csv(archivo, header=None, dtype=object, sep=None, engine="python")}
    hojas = pd.read_excel(archivo, sheet_name=None, header=None, dtype=object, engine=motor)
    return {k: v.dropna(how="all").dropna(axis=1, how="all") for k, v in hojas.items()}


def _tiene(s, kws):
    s = norm_texto(s)
    return any(k in s for k in kws)


def detectar_encabezado(df: pd.DataFrame, max_filas: int = 40) -> int:
    mejor, fila = -1, 0
    for i in range(min(max_filas, len(df))):
        vals = [texto(v) for v in df.iloc[i].tolist()]
        p = sum(1 for v in vals if v and _tiene(v, KW_COD)) * 2 \
            + sum(1 for v in vals if v and _tiene(v, KW_DESC)) * 2 \
            + sum(1 for v in vals if v and _tiene(v, KW_TAR)) * 2 \
            - sum(1 for v in vals if parse_pesos(v) is not None and not _tiene(v, KW_TAR))
        if p > mejor:
            mejor, fila = p, i
    return fila if mejor >= 2 else 0


def tabla_con_encabezado(df: pd.DataFrame, fila_enc: int) -> pd.DataFrame:
    enc = []
    for j, v in enumerate(df.iloc[fila_enc].tolist()):
        n = texto(v) or f"COL_{j + 1}"
        while n in enc:
            n += "_"
        enc.append(n)
    t = df.iloc[fila_enc + 1:].copy()
    t.columns = enc
    return t.dropna(how="all").reset_index(drop=True)


def _ratio_pesos(serie) -> float:
    vals = [v for v in serie.tolist() if texto(v)]
    if not vals:
        return 0.0
    ok = [parse_pesos(v) for v in vals]
    ok = [x for x in ok if x is not None and x > 0]
    return len(ok) / len(vals)


def _ratio_codigos(serie, base=None) -> float:
    vals = [texto(v) for v in serie.tolist() if texto(v)]
    if not vals:
        return 0.0
    if base is None:
        return sum(es_codigo(v) for v in vals) / len(vals)
    from core.homologar import resolver_codigo
    muestra = vals[:60]
    ok = sum(1 for v in muestra if es_codigo(v) and resolver_codigo(base, v)["codigo_vigente"])
    return ok / len(muestra)


def sugerir_columnas(t: pd.DataFrame, base=None) -> dict:
    cols = list(t.columns)
    # Tarifa: la columna con más valores en pesos, prefiriendo nombres de "acuerdo/contratada"
    cand_t = []
    for c in cols:
        r = _ratio_pesos(t[c])
        if r < 0.5:
            continue
        bonus = 0.3 if _tiene(c, KW_TAR) else 0
        bonus += 0.3 if _tiene(c, KW_TAR_PREFER) else 0
        bonus -= 0.4 if _tiene(c, KW_TAR_EVITAR) else 0
        if _tiene(c, KW_COD):
            bonus -= 1
        cand_t.append((r + bonus, c))
    tarifa = max(cand_t)[1] if cand_t else None
    # Código: columnas con "COD" o con muchos valores tipo código; gana la que más resuelve en la base
    cand_c = [c for c in cols if c != tarifa and (_tiene(c, KW_COD) or _ratio_codigos(t[c]) > 0.7)]
    codigo, mejor = None, 0
    for c in cand_c:
        r = _ratio_codigos(t[c], base) if base is not None else _ratio_codigos(t[c])
        if r > mejor:
            codigo, mejor = c, r
    if mejor < 0.2:
        codigo = None
    # Descripción: texto largo
    cand_d = []
    for c in cols:
        if c in (tarifa, codigo):
            continue
        vals = [texto(v) for v in t[c].tolist() if texto(v)]
        if not vals:
            continue
        largo = sum(len(v) for v in vals) / len(vals)
        letras = sum(1 for v in vals if re.search(r"[A-Za-z]{4,}", v)) / len(vals)
        cand_d.append((largo * letras + (40 if _tiene(c, KW_DESC) else 0), c))
    desc = max(cand_d)[1] if cand_d else None
    return {"codigo": codigo, "descripcion": desc, "tarifa": tarifa}


def elegir_hoja(hojas: dict) -> str:
    mejor, nombre = -1e9, next(iter(hojas))
    for k, df in hojas.items():
        if df.empty:
            continue
        f = detectar_encabezado(df)
        t = tabla_con_encabezado(df, f)
        cols = sugerir_columnas(t)
        p = sum(1 for v in cols.values() if v) * 10 + min(len(t), 200) / 100
        if _tiene(k, ("CONTRATAD", "ACORDAD", "TARIFA", "ANEXO")):
            p += 8
        if _tiene(k, ("PROPUESTA",)):
            p -= 3
        if p > mejor:
            mejor, nombre = p, k
    return nombre


def extraer_items(t: pd.DataFrame, col_cod, col_desc, col_tar) -> pd.DataFrame:
    """Tabla estándar: FILA, CODIGO_ANEXO, DESCRIPCION_ANEXO, TARIFA_ANEXO."""
    filas = []
    for i, r in t.iterrows():
        cod = texto(r[col_cod]) if col_cod else ""
        des = texto(r[col_desc]) if col_desc else ""
        tar = parse_pesos(r[col_tar]) if col_tar else None
        if not cod and not des:
            continue
        if tar is None and not cod:
            continue  # títulos o notas
        filas.append({"FILA": i + 1, "CODIGO_ANEXO": cod, "DESCRIPCION_ANEXO": des, "TARIFA_ANEXO": tar})
    return pd.DataFrame(filas, columns=["FILA", "CODIGO_ANEXO", "DESCRIPCION_ANEXO", "TARIFA_ANEXO"])
