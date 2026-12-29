"""Lectura del anexo tarifario tal como lo entrega el prestador (formato libre).

Incluye saneamiento de encabezados (incluso numéricos o sin letras), detección
robusta de columnas y lectura por bloques para anexos de hasta millones de ítems.
"""
import re
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

import config
from core.utils import texto, norm_texto, parse_pesos, es_codigo

KW_COD = ("COD", "CUPS", "CUM", "SUBCOD")
KW_DESC = ("DESCRIP", "DEFINICION", "NOMBRE", "SERVICIO", "TECNOLOG", "DETALLE", "PROCEDIMIENTO", "PRODUCTO")
KW_TAR = ("TARIFA", "VALOR", "PRECIO", "TOTAL", "ACUERDO", "CONTRAT")
KW_TAR_PREFER = ("ACUERDO", "CONTRAT", "DEFINIDA", "TOTAL", "ACORDAD", "2026", "2025")
KW_TAR_EVITAR = ("GERENCIA", "PROPUESTA", "SOAT", "ISS", "REFERENCIA")

_RE_LETRAS = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]")
_MAX_MUESTRA = 3000


def _tiene(s, kws):
    s = norm_texto(s)
    return any(k in s for k in kws)


def limpiar_encabezado(v, pos: int) -> tuple[str, str]:
    """Devuelve (nombre_con_letras, motivo_de_reparación). Nunca devuelve un nombre numérico."""
    s = texto(v)
    if not s:
        return f"COL_{pos + 1}", "encabezado vacío"
    s2 = s[:-2] if s.endswith(".0") and s[:-2].replace(".", "", 1).isdigit() else s
    if not _RE_LETRAS.search(s2):
        return f"COL_{pos + 1}", f"sin letras ('{s[:40]}')"
    limpio = re.sub(r"\s+", " ", s2).strip()[:120]
    return limpio, ""


def sanitizar_columnas(valores) -> tuple[list[str], list[dict]]:
    """Convierte una fila de encabezados en nombres únicos con letras y reporta reparaciones."""
    enc, reparaciones, vistos = [], [], {}
    for j, v in enumerate(valores):
        nombre, motivo = limpiar_encabezado(v, j)
        if motivo:
            reparaciones.append({"POSICION": j + 1, "ORIGINAL": texto(v) or "(vacío)",
                                 "NUEVO": nombre, "MOTIVO": motivo})
        base = nombre
        k = 2
        while nombre in vistos:
            nombre = f"{base}_{k}"
            k += 1
        if nombre != base:
            reparaciones.append({"POSICION": j + 1, "ORIGINAL": texto(v),
                                 "NUEVO": nombre, "MOTIVO": "encabezado duplicado"})
        vistos[nombre] = j
        enc.append(nombre)
    return enc, reparaciones


def _a_df(rows, ancho: int = None) -> pd.DataFrame:
    ancho = ancho or max((len(r) for r in rows), default=0)
    return pd.DataFrame([list(r) + [None] * (ancho - len(r)) for r in rows], dtype=object)


def leer_csv_flexible(archivo) -> dict:
    """Lee CSV probando separadores y codificaciones; último recurso de reparación."""
    try:
        archivo.seek(0)
    except Exception:
        pass
    try:
        with _sin_cerrar(archivo):
            df = pd.read_csv(archivo, header=None, dtype=object, sep=None, engine="python", encoding_errors="replace")
    except Exception:
        _reset(archivo)
        with _sin_cerrar(archivo):
            df = pd.read_csv(archivo, header=None, dtype=object, encoding="latin-1", encoding_errors="replace")
    return {"CSV": df.dropna(how="all").dropna(axis=1, how="all")}


def leer_libro(archivo) -> dict:
    """Devuelve {nombre_hoja: DataFrame crudo sin encabezado} con bajo consumo de memoria."""
    proteger_archivo(archivo)
    nombre = getattr(archivo, "name", str(archivo))
    low = str(nombre).lower()
    if low.endswith(".csv"):
        return leer_csv_flexible(archivo)
    try:
        archivo.seek(0)
    except Exception:
        pass
    if low.endswith(".xls"):
        return {k: v.dropna(how="all").dropna(axis=1, how="all")
                for k, v in pd.read_excel(archivo, sheet_name=None, header=None, dtype=object, engine="xlrd").items()}
    import openpyxl
    wb = openpyxl.load_workbook(archivo, read_only=True, data_only=True)
    out = {}
    for hoja in wb.sheetnames:
        rows = []
        for r in wb[hoja].iter_rows(values_only=True):
            if any(c is not None and str(c).strip() for c in r):
                rows.append(r)
        out[hoja] = _a_df(rows).dropna(how="all").dropna(axis=1, how="all") if rows else pd.DataFrame()
    wb.close()
    return out


def detectar_encabezado(df: pd.DataFrame, max_filas: int = 40) -> int:
    """Elige la fila de encabezados; penaliza filas compuestas solo por números."""
    mejor, fila, mejor_letras = -1e9, 0, 0
    for i in range(min(max_filas, len(df))):
        vals = [texto(v) for v in df.iloc[i].tolist()]
        letras = sum(1 for v in vals if _RE_LETRAS.search(v))
        sin_letras = sum(1 for v in vals if v and not _RE_LETRAS.search(v))
        p = (sum(1 for v in vals if v and _tiene(v, KW_COD)) * 3
             + sum(1 for v in vals if v and _tiene(v, KW_DESC)) * 3
             + sum(1 for v in vals if v and _tiene(v, KW_TAR)) * 3
             - sum(1 for v in vals if parse_pesos(v) is not None and not _tiene(v, KW_TAR))
             + min(letras, 12) * 0.4 - sin_letras * 0.3)
        if p > mejor and letras >= 1:
            mejor, fila, mejor_letras = p, i, letras
    return fila if mejor >= 2 and mejor_letras >= 1 else 0


def tabla_con_encabezado(df: pd.DataFrame, fila_enc: int, devolver_info: bool = False):
    """Aplica encabezados saneados (con letras, únicos). Devuelve (tabla, info) si devolver_info."""
    enc, reparaciones = sanitizar_columnas(df.iloc[fila_enc].tolist() if len(df) else [])
    t = df.iloc[fila_enc + 1:].copy()
    t.columns = enc
    t = t.dropna(how="all").reset_index(drop=True)
    if devolver_info:
        return t, {"fila_encabezado": fila_enc, "columnas": enc, "reparaciones": reparaciones}
    return t


def _muestra(serie) -> list:
    vals = [v for v in serie.head(_MAX_MUESTRA).tolist() if texto(v)]
    return vals


def _ratio_letras(serie) -> float:
    vals = _muestra(serie)
    if not vals:
        return 0.0
    return sum(1 for v in vals if len(_RE_LETRAS.findall(texto(v))) >= 3) / len(vals)


def _ratio_pesos(serie) -> float:
    vals = _muestra(serie)
    if not vals:
        return 0.0
    ok = [parse_pesos(v) for v in vals]
    ok = [x for x in ok if x is not None and x > 0]
    return len(ok) / len(vals)


def _ratio_codigos(serie, base=None) -> float:
    vals = [texto(v) for v in _muestra(serie)]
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
    # Tarifa: columna con más valores en pesos, prefiriendo "acuerdo/contratada"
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
    # Código: "COD" o muchos valores tipo código, sin confundir columnas de pesos
    cand_c = []
    for c in cols:
        if c == tarifa:
            continue
        if _tiene(c, KW_COD) or _ratio_codigos(t[c]) > 0.7:
            if _ratio_pesos(t[c]) > 0.7 and not _tiene(c, KW_COD):
                continue
            cand_c.append(c)
    codigo, mejor = None, 0
    for c in cand_c:
        r = _ratio_codigos(t[c], base) if base is not None else _ratio_codigos(t[c])
        if r > mejor:
            codigo, mejor = c, r
    if mejor < 0.2:
        codigo = None
    # Descripción: SOLO columnas con texto con letras (nunca una columna numérica)
    cand_d = []
    for c in cols:
        if c in (tarifa, codigo):
            continue
        vals = _muestra(t[c])
        if not vals:
            continue
        letras = _ratio_letras(t[c])
        if letras < 0.3:
            continue
        largo = sum(len(texto(v)) for v in vals) / len(vals)
        cand_d.append((largo * letras + (40 if _tiene(c, KW_DESC) else 0), c))
    desc = max(cand_d)[1] if cand_d else None
    return {"codigo": codigo, "descripcion": desc, "tarifa": tarifa}


def diagnostico_columnas(t: pd.DataFrame, sug: dict, info: dict = None) -> list[dict]:
    """Avisos legibles sobre encabezados reparados y mapeo detectado."""
    out = []
    for rep in (info or {}).get("reparaciones", []):
        out.append({"TIPO": "ENCABEZADO REPARADO", "COLUMNA": rep["NUEVO"],
                    "DETALLE": f"Posición {rep['POSICION']}: '{rep['ORIGINAL']}' ({rep['MOTIVO']})",
                    "REPARACION": f"Renombrada a '{rep['NUEVO']}' (con letras)"})
    for clave, etiqueta in (("codigo", "CÓDIGO"), ("descripcion", "DESCRIPCIÓN"), ("tarifa", "TARIFA")):
        col = sug.get(clave)
        if not col or col not in t.columns:
            out.append({"TIPO": f"{etiqueta} NO DETECTADA", "COLUMNA": "-",
                        "DETALLE": "No se encontró una columna confiable para este campo",
                        "REPARACION": "Selecciónala manualmente en los selectores de columnas"})
            continue
        if clave == "descripcion" and _ratio_letras(t[col]) < 0.3:
            out.append({"TIPO": "DESCRIPCIÓN SIN LETRAS", "COLUMNA": col,
                        "DETALLE": "La columna elegida contiene mayormente números",
                        "REPARACION": "Elige una columna con texto descriptivo"})
        if clave == "codigo" and _ratio_pesos(t[col]) > 0.7 and not _tiene(col, KW_COD):
            out.append({"TIPO": "CÓDIGO PARECE TARIFA", "COLUMNA": col,
                        "DETALLE": "La columna elegida contiene valores monetarios",
                        "REPARACION": "Verifica la columna CÓDIGO"})
    return out


def elegir_hoja(hojas: dict) -> str:
    mejor, nombre = -1e9, next(iter(hojas))
    for k, df in hojas.items():
        if df.empty:
            continue
        f = detectar_encabezado(df)
        t, info = tabla_con_encabezado(df, f, devolver_info=True)
        cols = sugerir_columnas(t)
        p = sum(1 for v in cols.values() if v) * 10 + min(len(t), 200) / 100
        p -= len(info["reparaciones"]) * 0.2
        if _tiene(k, ("CONTRATAD", "ACORDAD", "TARIFA", "ANEXO")):
            p += 8
        if _tiene(k, ("PROPUESTA",)):
            p -= 3
        if p > mejor:
            mejor, nombre = p, k
    return nombre


def extraer_items(t: pd.DataFrame, col_cod, col_desc, col_tar, base_fila: int = 1) -> pd.DataFrame:
    """Tabla estándar: FILA, CODIGO_ANEXO, DESCRIPCION_ANEXO, TARIFA_ANEXO."""
    if t.empty:
        return pd.DataFrame(columns=["FILA", "CODIGO_ANEXO", "DESCRIPCION_ANEXO", "TARIFA_ANEXO"])
    cods = t[col_cod].map(texto) if col_cod else pd.Series("", index=t.index)
    dess = t[col_desc].map(texto) if col_desc else pd.Series("", index=t.index)
    tars = t[col_tar].map(parse_pesos) if col_tar else pd.Series(None, index=t.index, dtype=object)
    mask = (cods != "") | (dess != "")
    if col_tar:
        mask &= ~((tars.isna()) & (cods == ""))
    out = pd.DataFrame({
        "FILA": [base_fila + i for i in range(len(t))],
        "CODIGO_ANEXO": cods[mask],
        "DESCRIPCION_ANEXO": dess[mask],
        "TARIFA_ANEXO": tars[mask],
    })
    return out.reset_index(drop=True)


# ------------------------- Lectura por bloques (alto volumen) -------------------------
def abrir_anexo(archivo, nombre: str = None) -> dict:
    """Inspecciona el archivo sin cargar sus datos: nombre, tipo y hojas."""
    proteger_archivo(archivo)
    nombre = nombre or getattr(archivo, "name", str(archivo))
    low = str(nombre).lower()
    if low.endswith(".csv"):
        return {"nombre": nombre, "tipo": "csv", "hojas": ["CSV"], "archivo": archivo}
    try:
        archivo.seek(0)
    except Exception:
        pass
    if low.endswith(".xls"):
        xl = pd.ExcelFile(archivo, engine="xlrd")
        hojas = list(xl.sheet_names)
        xl.close()
        if not hojas:
            raise ValueError("El archivo .xls no contiene hojas.")
        return {"nombre": nombre, "tipo": "xls", "hojas": hojas, "archivo": archivo}
    import openpyxl
    wb = openpyxl.load_workbook(archivo, read_only=True, data_only=True)
    hojas = list(wb.sheetnames)
    wb.close()
    if not hojas:
        raise ValueError("El archivo Excel no contiene hojas.")
    return {"nombre": nombre, "tipo": "xlsx", "hojas": hojas, "archivo": archivo}


def _reset(archivo):
    try:
        archivo.seek(0)
    except Exception:
        pass


def proteger_archivo(archivo):
    """Impide que pandas cierre el UploadedFile/BytesIO al leer por bloques o parcialmente."""
    if getattr(archivo, "_param_no_cerrar", False):
        return archivo
    try:
        archivo.close = lambda: None
        archivo._param_no_cerrar = True
    except Exception:  # noqa: BLE001
        pass
    return archivo


@contextmanager
def _sin_cerrar(archivo):
    yield proteger_archivo(archivo)


def _bloques_csv(reader, max_row: int = None):
    total = 0
    for bloque in reader:
        if max_row is not None:
            bloque = bloque.iloc[:max_row - total]
        if bloque.empty:
            return
        total += len(bloque)
        yield bloque.fillna("")
        if max_row is not None and total >= max_row:
            return


def iterar_filas_crudas(archivo, tipo: str, hoja: str, chunk_size: int = None,
                        max_row: int = None):
    """Yield DataFrames crudos (columnas 0..n) en bloques, sin cargar el archivo completo."""
    chunk_size = chunk_size or config.CHUNK_TECNOLOGIAS
    _reset(archivo)
    if tipo == "csv":
        try:
            with _sin_cerrar(archivo):
                reader = pd.read_csv(archivo, header=None, dtype=object, sep=None, engine="python",
                                     chunksize=chunk_size, encoding_errors="replace")
                yield from _bloques_csv(reader, max_row)
            return
        except Exception:  # noqa: BLE001
            pass
        _reset(archivo)
        with _sin_cerrar(archivo):
            reader = pd.read_csv(archivo, header=None, dtype=object, chunksize=chunk_size,
                                 encoding="latin-1", encoding_errors="replace", low_memory=False)
            yield from _bloques_csv(reader, max_row)
        return
    if tipo == "xls":
        df = pd.read_excel(archivo, sheet_name=hoja, header=None, dtype=object, engine="xlrd")
        for i in range(0, min(len(df), max_row or len(df)), chunk_size):
            yield df.iloc[i:i + chunk_size]
        return
    import openpyxl
    wb = openpyxl.load_workbook(archivo, read_only=True, data_only=True)
    try:
        ws = wb[hoja]
        rows, ancho = [], 0
        total = 0
        for r in ws.iter_rows(values_only=True, max_row=max_row):
            if any(c is not None and str(c).strip() for c in r):
                rows.append(r)
                ancho = max(ancho, len(r))
                if len(rows) >= chunk_size:
                    yield _a_df(rows, ancho)
                    total += len(rows)
                    rows = []
                    if max_row is not None and total >= max_row:
                        return
        if rows:
            yield _a_df(rows, ancho)
    finally:
        wb.close()


def contar_filas(archivo, tipo: str, hoja: str, fila_enc: int = 0) -> int:
    """Estimación rápida del número de filas de datos (sin leer toda la hoja)."""
    if tipo == "csv":
        tam = 1 << 20
        try:
            if hasattr(archivo, "getbuffer"):
                mv = memoryview(archivo.getbuffer())
                n = sum(bytes(mv[i:i + tam]).count(b"\n") for i in range(0, len(mv), tam))
                return max(n - fila_enc - 1, 0)
            with open(archivo if isinstance(archivo, (str, Path)) else archivo.name, "rb") as f:
                n = sum(chunk.count(b"\n") for chunk in iter(lambda: f.read(tam), b""))
            return max(n - fila_enc - 1, 0)
        except Exception:
            n = 0
            for bloque in iterar_filas_crudas(archivo, tipo, hoja):
                n += len(bloque)
            return max(n - fila_enc - 1, 0)
    if tipo == "xls":
        df = pd.read_excel(archivo, sheet_name=hoja, header=None, dtype=object, engine="xlrd")
        return max(len(df) - fila_enc - 1, 0)
    import openpyxl
    wb = openpyxl.load_workbook(archivo, read_only=True, data_only=True)
    try:
        ws = wb[hoja]
        max_row = ws.max_row
        if max_row:
            return max(int(max_row) - fila_enc - 1, 0)
        return max(sum(1 for _ in ws.iter_rows(values_only=True)) - fila_enc - 1, 0)
    finally:
        wb.close()


def elegir_hoja_stream(archivo, desc: dict, base=None) -> str:
    """Elige la hoja con mejores columnas usando solo encabezado y muestra."""
    mejor, nombre = -1e9, desc["hojas"][0]
    for hoja in desc["hojas"]:
        info = analizar_hoja_stream(archivo, desc["tipo"], hoja, contar=False)
        tabla, repar = info["muestra"], info["reparaciones"]
        if tabla.empty:
            continue
        sug = sugerir_columnas(tabla, base)
        p = sum(1 for v in sug.values() if v) * 10 - len(repar) * 0.2
        if _tiene(hoja, ("CONTRATAD", "ACORDAD", "TARIFA", "ANEXO")):
            p += 8
        if _tiene(hoja, ("PROPUESTA",)):
            p -= 3
        if p > mejor:
            mejor, nombre = p, hoja
    return nombre


def analizar_hoja_stream(archivo, tipo: str, hoja: str, max_filas: int = 40,
                         muestra: int = 2000, contar: bool = True, base=None) -> dict:
    """Lee solo el encabezado y una muestra para detectar columnas sin cargar el anexo."""
    trozos_enc, total_enc = [], 0
    for b in iterar_filas_crudas(archivo, tipo, hoja, chunk_size=max_filas + 2):
        trozos_enc.append(b)
        total_enc += len(b)
        if total_enc >= max_filas + 2:
            break
    prim = pd.concat(trozos_enc, ignore_index=True).iloc[:max_filas + 2] if trozos_enc else pd.DataFrame()
    fila_enc = detectar_encabezado(prim)
    _, info = tabla_con_encabezado(prim, fila_enc, devolver_info=True)
    cols = info["columnas"]
    m = min(muestra, config.CHUNK_TECNOLOGIAS)
    row_no = 0
    trozos = []
    for bloque in iterar_tabla_cruda(archivo, tipo, hoja, fila_enc, cols,
                                     chunk_size=m, max_rows=m):
        trozos.append(bloque)
        row_no += len(bloque)
        if row_no >= muestra:
            break
    tabla = pd.concat(trozos, ignore_index=True) if trozos else pd.DataFrame(columns=cols)
    sug = sugerir_columnas(tabla, base)
    avisos = diagnostico_columnas(tabla, sug, info)
    return {"hoja": hoja, "fila_enc": fila_enc, "columnas": cols,
            "reparaciones": info["reparaciones"], "avisos": avisos,
            "sugerencias": sug, "muestra": tabla,
            "filas_estimadas": contar_filas(archivo, tipo, hoja, fila_enc) if contar else 0}


def inspeccionar(archivo, tipo: str, hoja: str, fila_enc: int = None, muestra: int = 2000,
                 contar: bool = True, base=None) -> dict:
    """Inspecciona encabezado, columnas saneadas, avisos y muestra sin cargar el archivo completo."""
    if fila_enc is None:
        return analizar_hoja_stream(archivo, tipo, hoja, muestra=muestra, contar=contar, base=base)
    necesarias = max(fila_enc + 2, 42)
    trozos_enc, total_enc = [], 0
    for b in iterar_filas_crudas(archivo, tipo, hoja, chunk_size=necesarias):
        trozos_enc.append(b)
        total_enc += len(b)
        if total_enc >= necesarias:
            break
    prim = pd.concat(trozos_enc, ignore_index=True).iloc[:necesarias] if trozos_enc else pd.DataFrame()
    if prim.empty or fila_enc >= len(prim):
        return {"hoja": hoja, "fila_enc": fila_enc, "columnas": [],
                "reparaciones": [], "avisos": [], "sugerencias": {},
                "muestra": pd.DataFrame(), "filas_estimadas": 0}
    _, info = tabla_con_encabezado(prim, fila_enc, devolver_info=True)
    cols = info["columnas"]
    trozos = []
    for bloque in iterar_tabla_cruda(archivo, tipo, hoja, fila_enc, cols,
                                     chunk_size=muestra, max_rows=muestra):
        trozos.append(bloque)
    tabla = pd.concat(trozos, ignore_index=True) if trozos else pd.DataFrame(columns=cols)
    sug = sugerir_columnas(tabla, base)
    avisos = diagnostico_columnas(tabla, sug, info)
    return {"hoja": hoja, "fila_enc": fila_enc, "columnas": cols,
            "reparaciones": info["reparaciones"], "avisos": avisos,
            "sugerencias": sug, "muestra": tabla,
            "filas_estimadas": contar_filas(archivo, tipo, hoja, fila_enc) if contar else 0}


def iterar_tabla_cruda(archivo, tipo: str, hoja: str, fila_enc: int, columnas: list[str],
                       chunk_size: int = None, max_rows: int = None):
    """Yield bloques de la hoja ya con encabezados saneados (sin filtrar filas para conservar FILA)."""
    chunk_size = chunk_size or config.CHUNK_TECNOLOGIAS
    acum = []
    saltadas = 0
    vistos = 0
    listo_enc = False
    for bloque in iterar_filas_crudas(archivo, tipo, hoja, chunk_size=max(chunk_size, 100)):
        if not listo_enc:
            acum.append(bloque)
            tot = sum(len(x) for x in acum)
            if tot <= fila_enc + 1:
                continue
            bloque = pd.concat(acum, ignore_index=True).iloc[fila_enc + 1:]
            acum.clear()
            listo_enc = True
        if bloque.empty:
            continue
        if max_rows is not None and vistos + len(bloque) > max_rows:
            bloque = bloque.iloc[:max(0, max_rows - vistos)]
        if bloque.empty:
            return
        t = bloque.copy()
        ancho = t.shape[1]
        enc = list(columnas[:ancho]) + [f"COL_{j + 1}" for j in range(len(columnas), ancho)]
        t.columns = enc
        vistos += len(t)
        saltadas += 1
        yield t
        if max_rows is not None and vistos >= max_rows:
            return


def iterar_items(archivo, tipo: str, hoja: str, fila_enc: int, columnas: list[str],
                 col_cod, col_des, col_tar, chunk_size: int = None, max_items: int = None):
    """Yield bloques de ítems estandarizados con FILA absoluta (1-based)."""
    chunk_size = chunk_size or config.CHUNK_TECNOLOGIAS
    offset = 0
    for bloque in iterar_tabla_cruda(archivo, tipo, hoja, fila_enc, columnas, chunk_size=chunk_size):
        items = extraer_items(bloque, col_cod, col_des, col_tar, base_fila=fila_enc + 2 + offset)
        offset += len(bloque)
        if items.empty:
            continue
        yield items
        if max_items is not None and offset >= max_items:
            return
