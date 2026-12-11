"""Motor: cruza el anexo con la base y el reporte HAM y arma el 17.ANEX."""
import re
from datetime import datetime
from io import BytesIO

import pandas as pd
from rapidfuzz import fuzz, process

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
        if "Posible subc��digo" in r.get("detalle", ""):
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


def exportar_excel(tecnologias: pd.DataFrame, analisis: pd.DataFrame, resumen: dict,
                   comparativo: pd.DataFrame = None, contratos_info: pd.DataFrame = None) -> bytes:
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        tecnologias.to_excel(xw, sheet_name="Tecnologías_", index=False)
        listas = pd.DataFrame({
            "A": pd.Series(LISTA_TIPOS), "B": pd.Series(LISTA_CONT_OTROSI), "C": pd.Series(LISTA_REFERENTES)})
        listas.to_excel(xw, sheet_name="Hoja1", index=False, header=False)
        analisis.to_excel(xw, sheet_name="ANALISIS", index=False)
        pd.DataFrame(list(resumen.items()), columns=["INDICADOR", "VALOR"]).to_excel(
            xw, sheet_name="RESUMEN", index=False)
        extras = []
        if comparativo is not None and len(comparativo):
            cmp_ = comparativo.drop(columns=["FILA_ANALISIS"], errors="ignore")
            cmp_.to_excel(xw, sheet_name="CRUCE_HAM", index=False)
            extras.append("CRUCE_HAM")
            for accion, hoja in (("PARAMETRIZAR", "PARAMETRIZAR"), ("ELIMINAR", "ELIMINAR_DE_HAM"),
                                 ("ACTUALIZAR TARIFA", "ACTUALIZAR_TARIFA"), ("REVISAR", "REVISAR")):
                sub = cmp_[cmp_["ACCION"] == accion]
                if len(sub):
                    sub.to_excel(xw, sheet_name=hoja, index=False)
                    extras.append(hoja)
        if contratos_info is not None and len(contratos_info):
            contratos_info.to_excel(xw, sheet_name="CONTRATOS", index=False)
            extras.append("CONTRATOS")

        wb = xw.book
        azul = PatternFill("solid", fgColor="1F4E78")
        amarillo = PatternFill("solid", fgColor="FFF2CC")
        rojo = PatternFill("solid", fgColor="F8CBAD")
        verde = PatternFill("solid", fgColor="E2EFDA")
        hojas = ["Tecnologías_", "ANALISIS", "RESUMEN"] + extras
        for ws in (wb[n] for n in hojas):
            for c in ws[1]:
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = azul
                c.alignment = Alignment(wrap_text=True, vertical="center")
            ws.freeze_panes = "A2"
            for j, col in enumerate(ws.iter_cols(min_row=1, max_row=min(ws.max_row, 200)), 1):
                ancho = max((len(str(c.value)) for c in col if c.value is not None), default=8)
                ws.column_dimensions[get_column_letter(j)].width = min(max(10, ancho + 2), 60)
            ws.auto_filter.ref = ws.dimensions
        # Colores de estado
        t = wb["Tecnologías_"]
        col_estado = COLUMNAS_17ANEX.index("ESTADO") + 1
        for row in t.iter_rows(min_row=2):
            v = row[col_estado - 1].value
            row[col_estado - 1].fill = verde if v == "CUMPLE" else (amarillo if v == "SIN VALIDAR HAM" else rojo)
        a = wb["ANALISIS"]
        col_rev = COLS_ANALISIS.index("REVISAR") + 1
        for row in a.iter_rows(min_row=2):
            if row[col_rev - 1].value == "SI":
                for c in row:
                    c.fill = amarillo
        # Listas desplegables como en la plantilla
        n = max(t.max_row, 2)
        for col, rango in (("CONT_OTROSI", "$B$1:$B$2"), ("REFERENTE_TARIFA", "$C$1:$C$7"), ("TIPO", "$A$1:$A$7")):
            letra = get_column_letter(COLUMNAS_17ANEX.index(col) + 1)
            dv = DataValidation(type="list", formula1=f"Hoja1!{rango}", allow_blank=True)
            dv.add(f"{letra}2:{letra}{n + 500}")
            t.add_data_validation(dv)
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
