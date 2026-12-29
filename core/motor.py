"""Motor: cruza el anexo con la base y el reporte HAM y arma el 17.ANEX."""
import re
import zipfile
from collections import Counter
from datetime import datetime
from io import BytesIO
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz

import config
from config import COLUMNAS_17ANEX, LISTA_TIPOS, LISTA_CONT_OTROSI, LISTA_REFERENTES, TOLERANCIA_TARIFA
from core.homologar import resolver_codigo, revisar_subcodigo, VIGENTE, SUGERIDO
from core.utils import texto, norm_texto, redondear, norm_codigo, contratos_en_texto, nit_en_texto, limpiar_nit

COLS_ANALISIS = ["FILA", "CODIGO_ANEXO", "DESCRIPCION_ANEXO", "TARIFA_ANEXO", "TARIFA_REDONDEADA",
                 "TIPO", "CODIGO_FINAL", "DESCRIPCION_HAM", "ESTADO_CODIGO", "CAMBIO_CODIGO",
                 "SIMILITUD_DESC", "REVISAR", "OBSERVACION", "ALTERNATIVAS", "FUENTE"]


# ------------------------- Prestador y contratos -------------------------
def buscar_prestador(base, texto_busqueda: str) -> pd.DataFrame:
    """Busca en la matriz de contratos por número de contrato, NIT o nombre."""
    c = base.contratos
    s = texto(texto_busqueda).upper()
    if not s:
        return c.iloc[0:0]
    cons = contratos_en_texto(s)
    if cons:
        nits = c.loc[c["NUMERO_CONTRATO"].isin(cons), "NIT"].unique()
        if len(nits):
            return c[c["NIT"].isin(nits)]
    nit = nit_en_texto(s)
    if not nit and re.match(r"^[\d.\-\s]{6,15}$", s):
        nit = limpiar_nit(s)
    if nit:
        r = c[c["NIT"] == nit]
        if len(r):
            return r
    if len(s) >= 4 and not re.match(r"^[\d.\-\s]+$", s):
        sub = c[c["RAZON_SOCIAL"].astype(str).str.upper().str.contains(s, regex=False, na=False)]
        if len(sub):
            return sub
    q_tok = _tokens_nombre(re.sub(r"\d{5}[SC]\d+-\d{2}", " ", s))
    if not q_tok:
        return c.iloc[0:0]
    puntajes = {}
    for nombre in c["RAZON_SOCIAL"].unique():
        n_tok = _tokens_nombre(nombre)
        if not n_tok:
            continue
        p = sum(max(fuzz.ratio(qt, nt) for nt in n_tok) for qt in q_tok) / len(q_tok)
        puntajes[nombre] = p
    if not puntajes:
        return c.iloc[0:0]
    mejor = max(puntajes.values())
    if mejor < 80:
        return c.iloc[0:0]
    elegidos = [n for n, p in puntajes.items() if p >= mejor - 3]
    return c[c["RAZON_SOCIAL"].isin(elegidos)]


_STOP = {"TARIFA", "TARIFAS", "ANEXO", "ANEXOT", "ANEX", "TARIFARIO", "IPS", "SAS", "LTDA", "XLSX",
         "XLS", "DEL", "LOS", "LAS", "CONTRATO", "OTROSI", "PROPUESTA", "FINAL", "EPS", "S.A.S"}


def _tokens_nombre(s):
    return [w for w in norm_texto(s).split()
            if len(w) >= 4 and not any(ch.isdigit() for ch in w) and w not in _STOP]


def contratos_sugeridos(df_prest: pd.DataFrame, nombre_archivo: str = "") -> list:
    en_nombre = contratos_en_texto(nombre_archivo)
    todos = df_prest["NUMERO_CONTRATO"].tolist()
    if en_nombre:
        return [c for c in todos if c in en_nombre] or en_nombre
    if "ESTADOS" in df_prest.columns:
        leg = df_prest[df_prest["ESTADOS"].astype(str).str.upper().str.contains("LEGALIZ")]
        if len(leg):
            return leg["NUMERO_CONTRATO"].tolist()
    return todos


# ------------------------- Análisis fila por fila -------------------------
def analizar(base, items: pd.DataFrame, equivalencias: dict = None) -> pd.DataFrame:
    from core import equivalencias as EQ
    filas = []
    for _, it in items.iterrows():
        cod, des, tar = it.CODIGO_ANEXO, it.DESCRIPCION_ANEXO, it.TARIFA_ANEXO
        guardado = EQ.buscar(equivalencias, cod, des) if equivalencias else ""
        if guardado:
            r = resolver_codigo(base, guardado)
            if not r["codigo_vigente"]:
                r.update(codigo_vigente=guardado.upper())
            r.update(estado_codigo=VIGENTE, detalle=f"Equivalencia guardada por ti: {guardado}",
                     fuente="Equivalencias aprendidas", alternativas=[])
        else:
            r = resolver_codigo(base, cod, des)
            r = revisar_subcodigo(base, r, des)
        sim = r.get("similitud")
        if sim is None and r.get("descripcion_ham"):
            from core.homologar import similitud
            sim = similitud(des, r["descripcion_ham"])
        obs = [r.get("detalle", "")]
        revisar = r["estado_codigo"] != VIGENTE
        if r["estado_codigo"] == SUGERIDO and (sim or 0) >= 97:
            revisar = False  # coincidencia casi exacta por descripcion
        if tar is None or float(tar) == 0:
            if tar is not None and float(tar) == 0:
                obs.append("Tarifa en cero: se marca NO CUMPLE")
                tar = None
            else:
                obs.append("Sin tarifa")
            revisar = True
        elif round(tar, 6) != int(tar):
            obs.append(f"Tarifa con decimales ({tar}); se redondea")
        if sim is not None and sim < 60 and r.get("codigo_vigente"):
            obs.append(f"Descripcion poco parecida a HAM ({sim}%)")
            revisar = True
        if "Posible subcódigo" in r.get("detalle", ""):
            revisar = True
        cod_n = norm_codigo(cod)
        filas.append({
            "FILA": it.FILA, "CODIGO_ANEXO": cod, "DESCRIPCION_ANEXO": des, "TARIFA_ANEXO": tar,
            "TARIFA_REDONDEADA": redondear(tar), "TIPO": r["tipo"], "CODIGO_FINAL": r["codigo_vigente"],
            "DESCRIPCION_HAM": r["descripcion_ham"], "ESTADO_CODIGO": r["estado_codigo"],
            "CAMBIO_CODIGO": "SI" if (cod_n and r["codigo_vigente"] and cod_n.upper() != r["codigo_vigente"].upper()) else "NO",
            "SIMILITUD_DESC": sim, "REVISAR": "SI" if revisar else "NO",
            "OBSERVACION": " | ".join(o for o in obs if o),
            "ALTERNATIVAS": " || ".join(f"{a[0]} - {a[1]} ({a[3]}%)" for a in r.get("alternativas", [])[:5]),
            "FUENTE": r.get("fuente", ""),
        })
    df = pd.DataFrame(filas, columns=COLS_ANALISIS)
    return _resolver_duplicados_tarifa(df, base)


def reaplicar_codigos(base, analisis: pd.DataFrame) -> pd.DataFrame:
    """Despues de que el usuario corrige CODIGO_FINAL a mano, actualiza tipo y descripcion HAM."""
    a = analisis.copy()
    for i, r in a.iterrows():
        cf = norm_codigo(r.CODIGO_FINAL)
        if not cf or r.ESTADO_CODIGO == "CODIGO HAM EXISTENTE":
            continue
        res = resolver_codigo(base, cf)
        if res["codigo_vigente"] and (res["codigo_vigente"] != cf or texto(r.DESCRIPCION_HAM) != res["descripcion_ham"]):
            a.at[i, "CODIGO_FINAL"] = res["codigo_vigente"]
            a.at[i, "TIPO"] = res["tipo"]
            a.at[i, "DESCRIPCION_HAM"] = res["descripcion_ham"]
    return _resolver_duplicados_tarifa(a, base)


def _resolver_duplicados_tarifa(df: pd.DataFrame, base) -> pd.DataFrame:
    """Si un mismo CODIGO_FINAL queda con tarifas distintas, asigna subcodigo por descripcion o sugiere crear."""
    if df.empty or "CODIGO_FINAL" not in df.columns:
        return df
    a = df.copy()
    for cod, grp in a.groupby(a["CODIGO_FINAL"].map(lambda x: texto(x).upper()), dropna=False):
        cod = texto(cod).upper()
        if not cod:
            continue
        tarifas = {float(t) for t in grp["TARIFA_REDONDEADA"] if pd.notna(t) and float(t) != 0}
        if len(tarifas) <= 1:
            continue
        subs = base.subs_por_base.get(cod, []) if base is not None else []
        usados = set()
        for idx, r in grp.iterrows():
            desc = texto(r.DESCRIPCION_ANEXO)
            elegido = None
            mejor = 0
            # buscar subcodigo del mismo codigo cuya descripcion se parezca
            for s in subs:
                if s in usados:
                    continue
                sdesc = base.subcodigos.get(s, {}).get("desc", "")
                p = fuzz.token_set_ratio(norm_texto(desc), norm_texto(sdesc)) if desc and sdesc else 0
                # premio si hay pistas de numero/variante en la descripcion
                nums_r = set(re.findall(r"\b\d+\b", norm_texto(desc)))
                nums_s = set(re.findall(r"\b\d+\b", norm_texto(sdesc)))
                if nums_r and nums_r == nums_s:
                    p += 20
                if p > mejor:
                    mejor, elegido = p, s
            if elegido and mejor >= 60:
                usados.add(elegido)
                a.at[idx, "CODIGO_FINAL"] = elegido
                info = base.subcodigos.get(elegido, {})
                a.at[idx, "TIPO"] = "SUBCODIGOS"
                a.at[idx, "DESCRIPCION_HAM"] = info.get("desc", a.at[idx, "DESCRIPCION_HAM"])
                a.at[idx, "ESTADO_CODIGO"] = "SUBCODIGO ASIGNADO POR TARIFA"
                a.at[idx, "OBSERVACION"] = (texto(a.at[idx, "OBSERVACION"]) + f" | Codigo repetido con tarifas distintas: asignado subcodigo {elegido} por descripcion.").strip(" |")
                a.at[idx, "REVISAR"] = "SI" if mejor < 85 else a.at[idx, "REVISAR"]
            else:
                sug = f"{cod}-{int(r.TARIFA_REDONDEADA) if pd.notna(r.TARIFA_REDONDEADA) else 'X'}"
                a.at[idx, "OBSERVACION"] = (texto(a.at[idx, "OBSERVACION"]) + f" | Codigo repetido con tarifas distintas ({len(tarifas)} tarifas). No hay subcodigo claro; sugerir crear subcodigo (ej. {sug}) segun descripcion.").strip(" |")
                a.at[idx, "REVISAR"] = "SI"
                a.at[idx, "ESTADO_CODIGO"] = texto(a.at[idx, "ESTADO_CODIGO"]) or "REVISAR"
    return a


# ------------------------- 17.ANEX -------------------------
def armar_17anex(analisis: pd.DataFrame, nit: str, nombre: str, contratos: list,
                 cont_otrosi="CONTRATO", referente="PROPIAS", idx_ham: dict = None) -> pd.DataFrame:
    filas = []
    for con in contratos:
        for _, r in analisis.iterrows():
            cod_final = texto(r.CODIGO_FINAL)
            tar = r.TARIFA_REDONDEADA
            t_ham, estado = None, "SIN VALIDAR HAM"
            if idx_ham is not None:
                key = cod_final.upper()
                t_ham = idx_ham.get((con.upper(), key), idx_ham.get(("*", key)))
                if (con.upper(), key) not in idx_ham and ("*", key) not in idx_ham:
                    estado = "NO PARAMETRIZADO"
                elif t_ham is None or tar is None or float(tar) == 0:
                    estado = "NO CUMPLE"
                    if tar is not None and float(tar) == 0:
                        tar = None
                else:
                    t_ham = redondear(t_ham)
                    estado = "CUMPLE" if abs(t_ham - tar) <= TOLERANCIA_TARIFA else "NO CUMPLE"
            else:
                if tar is not None and float(tar) == 0:
                    estado = "NO CUMPLE"
                    tar = None
            if not cod_final:
                estado = "SIN CODIGO"
            filas.append({
                "NIT_PRESTADOR": str(nit), "NOMBRE_PRESTADOR": nombre, "CONT_OTROSI": cont_otrosi,
                "N_CONTRATO": con, "REFERENTE_TARIFA": referente, "PORCENTAJE_REFERENTE": None,
                "CODIGOS_PRESTADOR": texto(r.CODIGO_ANEXO) or cod_final,
                "DESCRIPCION_PRESTADOR": r.DESCRIPCION_ANEXO, "CANTIDAD": 1,
                "TARIFA_PRESTADOR": tar, "TIPO": r.TIPO, "CODIGO_HAM": cod_final,
                "DESCRIPCION_HAM": r.DESCRIPCION_HAM, "TARIFA_HAM": t_ham, "ESTADO": estado,
            })
    return pd.DataFrame(filas, columns=COLUMNAS_17ANEX)


def nombre_salida(nit, nombre) -> str:
    n = re.sub(r'[\\/:*?"<>|]+', "", texto(nombre).upper()).strip()
    n = re.sub(r"\s+", "_", n)
    return f"17.ANEX_{nit}_{n}.xlsx"


def _bloques_de_df(df: pd.DataFrame, tam: int = config.CHUNK_TECNOLOGIAS):
    if df is None or df.empty:
        return
    for i in range(0, len(df), max(tam, 1)):
        yield df.iloc[i:i + max(tam, 1)]


def _dividir_en_hojas(bloques_iter, prefijo: str, max_filas: int = None):
    """Yield (nombre_hoja, bloque) respetando el límite de filas por hoja de Excel."""
    max_filas = max_filas or (config.LIMITE_FILAS_HOJA_EXCEL - 1)
    idx, en_hoja = 1, 0
    for bloque in bloques_iter:
        if bloque is None or bloque.empty:
            continue
        pos = 0
        while pos < len(bloque):
            if en_hoja >= max_filas:
                idx += 1
                en_hoja = 0
            take = min(max_filas - en_hoja, len(bloque) - pos)
            nombre = prefijo if idx == 1 else f"{prefijo.rstrip('_')}_{idx}"
            yield nombre, bloque.iloc[pos:pos + take]
            pos += take
            en_hoja += take


def _postprocesar_xlsx(datos: bytes, info_hojas: dict) -> bytes:
    """Inyecta congelación de encabezado y anchos de columna que openpyxl write_only omite."""
    if not info_hojas:
        return datos
    src, dst = BytesIO(datos), BytesIO()
    try:
        with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                contenido = zin.read(item.filename)
                nombre = info_hojas.get(item.filename)
                if nombre and item.filename.startswith("xl/worksheets/sheet") and item.filename.endswith(".xml"):
                    cfg_h = info_hojas[nombre]
                    s = contenido.decode("utf-8")
                    if cfg_h.get("congelar"):
                        s = s.replace('<sheetView workbookViewId="0">',
                                      '<sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" '
                                      'activePane="bottomLeft" state="frozen"/>', 1)
                    anchos = cfg_h.get("anchos") or {}
                    if anchos:
                        cols = "<cols>" + "".join(
                            f'<col min="{j}" max="{j}" width="{w}" customWidth="1"/>'
                            for j, w in sorted(anchos.items())) + "</cols>"
                        s = s.replace("<sheetData>", cols + "<sheetData>", 1)
                    contenido = s.encode("utf-8")
                zout.writestr(item, contenido)
        return dst.getvalue()
    except Exception:  # noqa: BLE001
        return datos


def exportar_excel_bloques(tecnologias_iter, analisis_iter, resumen: dict,
                           comparativo_iter=None, contratos_info=None) -> bytes:
    """Escribe el 17.ANEX en modo streaming (sin cargar millones de filas en memoria)."""
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook(write_only=True)
    azul = PatternFill("solid", fgColor="1F4E78")
    amarillo = PatternFill("solid", fgColor="FFF2CC")
    rojo = PatternFill("solid", fgColor="F8CBAD")
    verde = PatternFill("solid", fgColor="E2EFDA")
    font_hdr = Font(bold=True, color="FFFFFF")
    align_hdr = Alignment(wrap_text=True, vertical="center")
    max_estilo = config.MAX_FILAS_ESTILO_EXCEL
    info = {}
    validaciones = {
        "CONT_OTROSI": "$B$1:$B$2",
        "REFERENTE_TARIFA": "$C$1:$C$7",
        "TIPO": "$A$1:$A$7",
    }

    def crear_hoja(nombre, columnas, con_validaciones=False):
        ws = wb.create_sheet(nombre)
        hdr = []
        for c in columnas:
            cel = WriteOnlyCell(ws, value=c)
            cel.font, cel.fill, cel.alignment = font_hdr, azul, align_hdr
            hdr.append(cel)
        ws.append(hdr)
        anchos = {j: min(max(10, len(str(c)) + 2), 60) for j, c in enumerate(columnas, 1)}
        info[nombre] = {"anchos": anchos, "congelar": True, "filas": 1, "ws": ws, "vacio": True}
        if con_validaciones:
            for col, rango in validaciones.items():
                if col in columnas:
                    letra = get_column_letter(columnas.index(col) + 1)
                    dv = DataValidation(type="list", formula1=f"Hoja1!{rango}", allow_blank=True)
                    dv.add(f"{letra}2:{letra}{config.LIMITE_FILAS_HOJA_EXCEL}")
                    ws.data_validations.append(dv)
        return ws

    def escribir(ws, nombre, columnas, bloque, fills=None):
        h = info[nombre]
        col_estado = COLUMNAS_17ANEX.index("ESTADO") + 1 if fills == "tec" else None
        col_rev = COLS_ANALISIS.index("REVISAR") + 1 if fills == "ana" else None
        for fila in bloque.itertuples(index=False, name=None):
            h["filas"] += 1
            n = h["filas"]
            if h["filas"] <= max_estilo + 1:
                for j, v in enumerate(fila, 1):
                    w = len(str(v)) if v is not None else 0
                    if w + 2 > h["anchos"].get(j, 10):
                        h["anchos"][j] = min(max(10, w + 2), 60)
            if fills and n <= max_estilo + 1:
                celdas = []
                for j, v in enumerate(fila, 1):
                    cel = None
                    if col_estado and j == col_estado:
                        cel = WriteOnlyCell(ws, value=v)
                        cel.fill = verde if v == "CUMPLE" else (amarillo if v == "SIN VALIDAR HAM" else rojo)
                    elif col_rev and fila[col_rev - 1] == "SI":
                        cel = WriteOnlyCell(ws, value=v)
                        cel.fill = amarillo
                    celdas.append(cel if cel is not None else v)
                ws.append(celdas)
            else:
                ws.append(list(fila))
            h["vacio"] = False
        if not bloque.empty:
            ws.auto_filter.ref = f"A1:{get_column_letter(len(columnas))}{max(h['filas'], 2)}"

    for nombre, bloque in _dividir_en_hojas(tecnologias_iter, "Tecnologías_"):
        ws = crear_hoja(nombre, COLUMNAS_17ANEX, con_validaciones=True) if nombre not in info else info[nombre]["ws"]
        escribir(ws, nombre, COLUMNAS_17ANEX, bloque, fills="tec")
    if "Tecnologías_" not in info:
        crear_hoja("Tecnologías_", COLUMNAS_17ANEX, con_validaciones=True)

    crear_hoja("Hoja1", ["A", "B", "C"])
    ws_listas = info["Hoja1"]["ws"]
    for a, b, c in zip(LISTA_TIPOS, LISTA_CONT_OTROSI + [""] * len(LISTA_TIPOS),
                       LISTA_REFERENTES + [""] * len(LISTA_TIPOS)):
        ws_listas.append([a, b, c])
    info["Hoja1"]["vacio"] = False

    for nombre, bloque in _dividir_en_hojas(analisis_iter, "ANALISIS"):
        ws = crear_hoja(nombre, COLS_ANALISIS) if nombre not in info else info[nombre]["ws"]
        escribir(ws, nombre, COLS_ANALISIS, bloque, fills="ana")
    if "ANALISIS" not in info:
        crear_hoja("ANALISIS", COLS_ANALISIS)

    crear_hoja("RESUMEN", ["INDICADOR", "VALOR"])
    for k, v in (resumen or {}).items():
        info["RESUMEN"]["ws"].append([k, v])
    info["RESUMEN"]["vacio"] = False

    acc_hojas = [("CRUCE_HAM", None), ("PARAMETRIZAR", "PARAMETRIZAR"),
                 ("ELIMINAR_DE_HAM", "ELIMINAR"), ("ACTUALIZAR_TARIFA", "ACTUALIZAR TARIFA"),
                 ("REVISAR", "REVISAR")]
    if comparativo_iter is not None:
        from core.ham import COLUMNAS_CMP
        col_cmp = [c for c in COLUMNAS_CMP if c != "FILA_ANALISIS"]
        for nombre, _ in acc_hojas:
            crear_hoja(nombre, col_cmp)
        for bloque in comparativo_iter:
            if bloque is None or bloque.empty:
                continue
            sub = bloque.drop(columns=["FILA_ANALISIS"], errors="ignore")
            for name in col_cmp:
                if name not in sub.columns:
                    sub[name] = None
            sub = sub[col_cmp]
            escribir(info["CRUCE_HAM"]["ws"], "CRUCE_HAM", col_cmp, sub)
            for nombre, accion in acc_hojas[1:]:
                parte = sub[sub["ACCION"] == accion]
                if not parte.empty:
                    escribir(info[nombre]["ws"], nombre, col_cmp, parte)
        for nombre, _ in acc_hojas:
            h = info[nombre]
            if h["vacio"]:
                ws_v = h["ws"]
                if getattr(ws_v, "_rows", None) is not None:
                    ws_v._rows.close()
                if getattr(ws_v, "_writer", None) is not None:
                    ws_v._writer.close()
                wb._sheets.remove(ws_v)
                del info[nombre]

    if contratos_info is not None and not contratos_info.empty:
        cols = list(contratos_info.columns)
        crear_hoja("CONTRATOS", cols)
        for bloque in _bloques_de_df(contratos_info):
            escribir(info["CONTRATOS"]["ws"], "CONTRATOS", cols, bloque)

    mapa = {}
    for i, ws in enumerate(wb._sheets, 1):
        if ws.title in info:
            mapa[f"xl/worksheets/sheet{i}.xml"] = ws.title
    post = {}
    for ruta, nombre in mapa.items():
        post[ruta] = nombre
        post[nombre] = info[nombre]
    buf = BytesIO()
    wb.save(buf)
    return _postprocesar_xlsx(buf.getvalue(), post)


def exportar_excel(tecnologias: pd.DataFrame, analisis: pd.DataFrame, resumen: dict,
                   comparativo: pd.DataFrame = None, contratos_info: pd.DataFrame = None) -> bytes:
    cmp_iter = None
    if comparativo is not None and not comparativo.empty:
        cmp_iter = _bloques_de_df(comparativo)
    return exportar_excel_bloques(_bloques_de_df(tecnologias), _bloques_de_df(analisis),
                                  resumen, cmp_iter, contratos_info)


def extraer_modificados(analisis: pd.DataFrame, original: pd.DataFrame = None,
                        comparativo: pd.DataFrame = None) -> pd.DataFrame:
    """Devuelve solo las filas modificadas (código homologado, editado, subcódigo o tarifa ajustada)."""
    cols_out = [
        "FILA", "ORIGEN_CAMBIO", "CODIGO_ANEXO", "CODIGO_SISTEMA", "CODIGO_FINAL",
        "DESCRIPCION_ANEXO", "DESCRIPCION_HAM", "TARIFA_ANEXO", "TARIFA_REDONDEADA",
        "DIF_TARIFA", "ESTADO_CODIGO", "FUENTE", "OBSERVACION",
    ]
    if analisis is None or analisis.empty:
        return pd.DataFrame(columns=cols_out)

    orig_map = {}
    if original is not None and not original.empty and "FILA" in original.columns:
        orig_map = {r["FILA"]: texto(r["CODIGO_FINAL"]).upper() for _, r in original.iterrows()}

    acc_map = {}
    if comparativo is not None and not comparativo.empty and "FILA_ANALISIS" in comparativo.columns:
        for fa, grp in comparativo.groupby("FILA_ANALISIS"):
            if pd.notna(fa):
                accs = sorted({texto(x) for x in grp["ACCION"] if texto(x)})
                if accs:
                    acc_map[int(fa)] = ", ".join(accs)

    filas = []
    for idx, r in analisis.iterrows():
        cod_orig = texto(r.get("CODIGO_ANEXO")).upper()
        cod_fin = texto(r.get("CODIGO_FINAL")).upper()
        cod_sis = orig_map.get(r.get("FILA"), cod_fin)
        tar_orig = r.get("TARIFA_ANEXO")
        tar_red = r.get("TARIFA_REDONDEADA")
        obs = texto(r.get("OBSERVACION"))
        est = texto(r.get("ESTADO_CODIGO"))
        fuente = texto(r.get("FUENTE"))

        motivos = []
        if cod_orig != cod_sis and (cod_orig or cod_sis):
            if est == "SUBCODIGO ASIGNADO POR TARIFA":
                motivos.append("Subcódigo por tarifa")
            elif "Equivalencias" in fuente:
                motivos.append("Equivalencia guardada")
            elif not cod_orig and cod_sis:
                motivos.append("Código sugerido")
            else:
                motivos.append("Código homologado")
        if orig_map and cod_sis != cod_fin:
            motivos.append("Editado en revisión")
        elif not orig_map and cod_orig != cod_fin and (cod_orig or cod_fin):
            motivos.append("Código homologado")
        if pd.notna(tar_orig) and pd.notna(tar_red) and round(float(tar_orig), 4) != round(float(tar_red), 4):
            motivos.append("Tarifa redondeada")
        if "Tarifa en cero" in obs:
            motivos.append("Tarifa en cero")
        if "USAR CÓDIGO HAM" in obs or "Código tomado de HAM" in obs:
            motivos.append("Código HAM aplicado")

        if not motivos:
            continue

        dif = None
        if pd.notna(tar_orig) and pd.notna(tar_red):
            dif = round(float(tar_red) - float(tar_orig), 2)

        row = {
            "FILA": r.get("FILA"),
            "ORIGEN_CAMBIO": " · ".join(dict.fromkeys(motivos)),
            "CODIGO_ANEXO": texto(r.get("CODIGO_ANEXO")),
            "CODIGO_SISTEMA": cod_sis,
            "CODIGO_FINAL": cod_fin,
            "DESCRIPCION_ANEXO": texto(r.get("DESCRIPCION_ANEXO")),
            "DESCRIPCION_HAM": texto(r.get("DESCRIPCION_HAM")),
            "TARIFA_ANEXO": tar_orig,
            "TARIFA_REDONDEADA": tar_red,
            "DIF_TARIFA": dif,
            "ESTADO_CODIGO": est,
            "FUENTE": fuente,
            "OBSERVACION": obs,
        }
        if acc_map:
            row["ACCION_HAM"] = acc_map.get(idx, "")
        filas.append(row)

    df = pd.DataFrame(filas)
    if df.empty:
        return pd.DataFrame(columns=cols_out + (["ACCION_HAM"] if acc_map else []))
    return df


def exportar_modificados_excel(modificados: pd.DataFrame, nit: str = "", nombre: str = "",
                               comparativo: pd.DataFrame = None) -> bytes:
    """Genera un Excel limpio y formateado con los ítems modificados y cambios pendientes en HAM."""
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        modificados.to_excel(xw, sheet_name="MODIFICADOS", index=False)
        resumen_rows = [
            ("Prestador", f"{nit} - {nombre}".strip(" -") or "Sin especificar"),
            ("Fecha exportación", datetime.now().strftime("%Y-%m-%d %H:%M")),
            ("Total ítems modificados", len(modificados)),
        ]
        if not modificados.empty and "ORIGEN_CAMBIO" in modificados.columns:
            for k, v in modificados["ORIGEN_CAMBIO"].value_counts().items():
                resumen_rows.append((f"Tipo: {k}", int(v)))
        pd.DataFrame(resumen_rows, columns=["INDICADOR", "VALOR"]).to_excel(
            xw, sheet_name="RESUMEN_CAMBIOS", index=False
        )
        hojas = ["MODIFICADOS", "RESUMEN_CAMBIOS"]
        if comparativo is not None and not comparativo.empty:
            cambios_ham = comparativo[comparativo["ACCION"] != "OK"].drop(columns=["FILA_ANALISIS"], errors="ignore")
            if not cambios_ham.empty:
                cambios_ham.to_excel(xw, sheet_name="CAMBIOS_HAM", index=False)
                hojas.append("CAMBIOS_HAM")

        wb = xw.book
        header_fill = PatternFill("solid", fgColor="0F172A")
        for ws in (wb[h] for h in hojas):
            for c in ws[1]:
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = header_fill
                c.alignment = Alignment(wrap_text=True, vertical="center")
            ws.freeze_panes = "A2"
            for j, col in enumerate(ws.iter_cols(min_row=1, max_row=min(ws.max_row, config.MAX_FILAS_ESTILO_EXCEL)), 1):
                ancho = max((len(str(c.value)) for c in col if c.value is not None), default=10)
                ws.column_dimensions[get_column_letter(j)].width = min(max(12, ancho + 3), 58)
            ws.auto_filter.ref = ws.dimensions
    return buf.getvalue()


def resumen(analisis: pd.DataFrame, tecnologias: pd.DataFrame, nit, nombre, contratos, comparativo=None) -> dict:
    r = {
        "Prestador": f"{nit} - {nombre}",
        "Contratos": ", ".join(contratos),
        "Fecha de proceso": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Ítems del anexo": len(analisis),
        "Códigos vigentes sin cambio": int((analisis.ESTADO_CODIGO == VIGENTE).sum()),
        "Códigos homologados (cambiaron)": int((analisis.CAMBIO_CODIGO == "SI").sum()),
        "Ítems para revisar": int((analisis.REVISAR == "SI").sum()),
        "Filas 17.ANEX": len(tecnologias),
        "CUMPLE": int((tecnologias.ESTADO == "CUMPLE").sum()),
        "NO CUMPLE": int((tecnologias.ESTADO == "NO CUMPLE").sum()),
        "NO PARAMETRIZADO": int((tecnologias.ESTADO == "NO PARAMETRIZADO").sum()),
        "SIN VALIDAR HAM": int((tecnologias.ESTADO == "SIN VALIDAR HAM").sum()),
    }
    if comparativo is not None and len(comparativo):
        for acc, n in comparativo["ACCION"].value_counts().items():
            r[f"Cruce HAM - {acc}"] = int(n)
    return r


# ------------------------- Alto volumen (procesamiento por bloques) -------------------------
def analizar_por_bloques(base, items_iter, equivalencias: dict = None):
    """Yield bloques analizados sin acumular todo el anexo en memoria."""
    for bloque in items_iter:
        if bloque is None or bloque.empty:
            continue
        yield analizar(base, bloque, equivalencias)


def procesar_volumen(base, archivo, tipo: str, hoja: str, fila_enc: int, columnas: list,
                     col_cod, col_des, col_tar, equivalencias: dict = None, clave: str = "anexo",
                     max_tecnologias: int = None, callback=None) -> dict:
    """Analiza un anexo grande por bloques y persiste cada bloque en parquet dentro de VOLUMEN_DIR."""
    from core import anexo as AX
    max_tecnologias = max_tecnologias or config.CAPACIDAD_MAX_TECNOLOGIAS
    carpeta = config.VOLUMEN_DIR / re.sub(r"[^A-Za-z0-9_-]+", "_", texto(clave) or "anexo")
    for p in carpeta.glob("*.parquet"):
        try:
            p.unlink()
        except Exception:  # noqa: BLE001
            pass
    carpeta.mkdir(parents=True, exist_ok=True)
    archivos, total, revisar, cambios, estados = [], 0, 0, 0, Counter()
    vista = []
    items_iter = AX.iterar_items(archivo, tipo, hoja, fila_enc, columnas,
                                 col_cod, col_des, col_tar, chunk_size=config.CHUNK_TECNOLOGIAS,
                                 max_items=max_tecnologias)
    for n, bloque in enumerate(analizar_por_bloques(base, items_iter, equivalencias), 1):
        if total + len(bloque) > max_tecnologias:
            bloque = bloque.iloc[:max(0, max_tecnologias - total)]
        if bloque.empty:
            break
        ruta = carpeta / f"analisis_{n:05d}.parquet"
        bloque.to_parquet(ruta, index=False)
        archivos.append(str(ruta))
        total += len(bloque)
        revisar += int((bloque["REVISAR"] == "SI").sum())
        cambios += int((bloque["CAMBIO_CODIGO"] == "SI").sum())
        estados.update(bloque["ESTADO_CODIGO"].astype(str).value_counts().to_dict())
        if len(vista) < config.MAX_FILAS_VISTA:
            vista.append(bloque.head(config.MAX_FILAS_VISTA - len(vista)))
        if callback:
            callback(total, n)
    return {"carpeta": str(carpeta), "archivos": archivos, "filas": total,
            "revisar": revisar, "cambios": cambios, "estados": dict(estados),
            "vista": pd.concat(vista, ignore_index=True) if vista else pd.DataFrame(columns=COLS_ANALISIS),
            "max_tecnologias": max_tecnologias, "limitado": total >= max_tecnologias}


def iterar_analisis_volumen(meta: dict):
    """Yield bloques del análisis persistido en disco."""
    for ruta in meta.get("archivos", []):
        p = Path(ruta)
        if p.exists():
            yield pd.read_parquet(p)


def resumen_volumen(meta: dict, nit, nombre, contratos, cmp_contadores: dict = None) -> dict:
    r = {
        "Prestador": f"{nit} - {nombre}",
        "Contratos": ", ".join(contratos),
        "Fecha de proceso": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Ítems del anexo": int(meta.get("filas", 0)),
        "Códigos vigentes sin cambio": int(meta.get("estados", {}).get(VIGENTE, 0)),
        "Códigos homologados (cambiaron)": int(meta.get("cambios", 0)),
        "Ítems para revisar": int(meta.get("revisar", 0)),
    }
    for k, v in (cmp_contadores or {}).items():
        r[f"Cruce HAM - {k}"] = int(v)
    return r


def armar_17anex_bloques(analisis_iter, nit, nombre, contratos, cont_otrosi="CONTRATO",
                         referente="PROPIAS", idx_ham: dict = None,
                         chunk_size: int = config.CHUNK_TECNOLOGIAS):
    """Yield bloques del 17.ANEX a partir de bloques de análisis."""
    for bloque in analisis_iter:
        if bloque is None or bloque.empty:
            continue
        for i in range(0, len(bloque), max(chunk_size // max(len(contratos), 1), 1)):
            yield armar_17anex(bloque.iloc[i:i + max(chunk_size // max(len(contratos), 1), 1)],
                               nit, nombre, contratos, cont_otrosi, referente, idx_ham)


def resumir_comparativo_iter(cmp_iter, carpeta: str = None):
    """Cuenta acciones del cruce y opcionalmente persiste los bloques en parquet."""
    cont = Counter()
    archivos = []
    if carpeta:
        p_carp = Path(carpeta) / "cruce"
        p_carp.mkdir(parents=True, exist_ok=True)
        for old in p_carp.glob("*.parquet"):
            try:
                old.unlink()
            except Exception:  # noqa: BLE001
                pass
    for n, bloque in enumerate(cmp_iter, 1):
        if bloque is None or bloque.empty:
            continue
        cont.update(bloque["ACCION"].astype(str).value_counts().to_dict())
        if carpeta:
            ruta = p_carp / f"cruce_{n:05d}.parquet"
            bloque.to_parquet(ruta, index=False)
            archivos.append(str(ruta))
    return dict(cont), archivos


def iterar_csv_bloques(bloques_iter, columnas: list) -> bytes:
    """Genera CSV en bloques con encabezado una sola vez (UTF-8 BOM para Excel)."""
    buf = BytesIO()
    primero = True
    for bloque in bloques_iter:
        if bloque is None or bloque.empty:
            continue
        b = bloque.reindex(columns=columnas)
        buf.write(b.to_csv(index=False, header=primero).encode("utf-8-sig" if primero else "utf-8"))
        primero = False
    if primero:
        buf.write((",".join(columnas) + "\n").encode("utf-8-sig"))
    return buf.getvalue()
