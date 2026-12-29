"""Lectura del reporte HAM 'servicios_por_contratos_ham' (lo que ya está parametrizado)."""
from collections import Counter

import pandas as pd

from core.anexo import leer_libro, detectar_encabezado, tabla_con_encabezado, _tiene
from core.utils import texto, norm_codigo, norm_texto, parse_pesos, contratos_en_texto, limpiar_nit


def leer_reporte_ham(archivo):
    hojas = leer_libro(archivo)
    nombre = max(hojas, key=lambda k: len(hojas[k]))
    df = hojas[nombre]
    return nombre, tabla_con_encabezado(df, detectar_encabezado(df))


def sugerir_columnas_ham(t: pd.DataFrame) -> dict:
    cols = list(t.columns)
    exactos = {norm_texto(c).replace(" ", ""): c for c in cols}

    def exacto(*nombres):
        for n in nombres:
            if n in exactos:
                return exactos[n]
        return None

    def pick(*grupos, evitar=()):
        for kws in grupos:
            for c in cols:
                if _tiene(c, kws) and not _tiene(c, evitar):
                    return c
        return None

    return {
        # Formato real de HAM: NUMEROCONTRATO, NIT, ESTADO, CODIGO, TIPO, DESCRIPCION, VALORUNITARIO
        "codigo": exacto("CODIGO", "CODIGOHAM") or pick(("CODIGO", "CUPS"), evitar=("HAB", "PADRE", "PRESTADOR", "CONTRATO")),
        "tarifa": exacto("VALORUNITARIO", "TARIFAHAM", "TARIFA") or pick(("TARIFA", "VALOR"), evitar=("TOTAL", "MONTO", "REFERENTE")),
        "contrato": exacto("NUMEROCONTRATO", "NCONTRATO", "CONTRATO") or pick(("CONTRATO",)),
        "nit": exacto("NIT", "NITPRESTADOR") or pick(("NIT",)),
        "estado": exacto("ESTADO"),
        "descripcion": exacto("DESCRIPCION", "DESCRIPCIONHAM") or pick(("DESCRIP",)),
        "tipo": exacto("TIPO"),
    }


def _contrato(v) -> str:
    c = contratos_en_texto(texto(v))
    return c[0] if c else texto(v).upper()


def tabla_ham(t: pd.DataFrame, cols: dict, nit: str = None, solo_activos: bool = True) -> pd.DataFrame:
    """Una fila por (contrato, código) con la tarifa más frecuente entre municipios."""
    d = t.copy()
    if cols.get("nit") and nit:
        nit_n = limpiar_nit(nit)
        if nit_n:
            d = d[d[cols["nit"]].map(limpiar_nit) == nit_n]
    if solo_activos and cols.get("estado"):
        d = d[d[cols["estado"]].map(lambda x: texto(x).upper()).isin(["ACTIVO", "ACTIVA", "ACT", "A", "TRUE", "SI", "SÍ", "1", "VIGENTE", ""])]
    filas = {}
    for _, r in d.iterrows():
        cod = norm_codigo(r[cols["codigo"]]).upper()
        if not cod:
            continue
        con = _contrato(r[cols["contrato"]]) if cols.get("contrato") else "*"
        f = filas.setdefault((con, cod), {"tarifas": [], "desc": texto(r[cols["descripcion"]]) if cols.get("descripcion") else "",
                                          "tipo": texto(r[cols["tipo"]]) if cols.get("tipo") else ""})
        f["tarifas"].append(parse_pesos(r[cols["tarifa"]]))
    out = []
    for (con, cod), f in filas.items():
        vals = [v for v in f["tarifas"] if v is not None]
        comun = Counter(vals).most_common(1)[0][0] if vals else None
        out.append({"CONTRATO": con, "CODIGO": cod, "TARIFA_HAM": comun, "DESCRIPCION_HAM": f["desc"],
                    "TIPO_HAM": f["tipo"], "N_REGISTROS": len(f["tarifas"]),
                    "TARIFAS_DISTINTAS": len(set(vals))})
    return pd.DataFrame(out, columns=["CONTRATO", "CODIGO", "TARIFA_HAM", "DESCRIPCION_HAM", "TIPO_HAM",
                                      "N_REGISTROS", "TARIFAS_DISTINTAS"])


def indice_ham(tabla: pd.DataFrame) -> dict:
    """{(contrato, codigo): tarifa} y {('*', codigo): tarifa} como respaldo."""
    idx = {}
    for r in tabla.itertuples():
        idx.setdefault((r.CONTRATO, r.CODIGO), r.TARIFA_HAM)
        idx.setdefault(("*", r.CODIGO), r.TARIFA_HAM)
    return idx


def _desc_completa(base, cod, desc_ham=""):
    """Para subcódigos HAM muestra la descripción completa del maestro (HAM solo trae el complemento)."""
    if base is not None:
        for maestro in (base.subcodigos, base.paquetes, base.apoyos):
            if cod in maestro:
                return maestro[cod]["desc"]
    return desc_ham or ""


def _codigo_ham_equivalente(r, tabla_con, ya_usados, base=None, solo_misma_base=False, piso=0):
    """Busca en HAM (mismo contrato) un código con la MISMA tarifa y descripción parecida
    (ej. el anexo dice 890308 'PAQ ... 4 HORAS' y en HAM está P890208-1 con esa tarifa)."""
    from core.homologar import similitud
    if r.TARIFA_REDONDEADA is None:
        return None, 0
    cod_base = texto(r.CODIGO_FINAL).upper().split("-")[0]
    cands = tabla_con[(tabla_con.TARIFA_HAM.notna())
                      & ((tabla_con.TARIFA_HAM - r.TARIFA_REDONDEADA).abs() <= 1)]
    mejor, puntaje = None, 0
    for h in cands.itertuples():
        misma_base = h.CODIGO.split("-")[0].lstrip("P") == cod_base
        if solo_misma_base and (not misma_base or h.CODIGO == texto(r.CODIGO_FINAL).upper()):
            continue
        p = similitud(r.DESCRIPCION_ANEXO, _desc_completa(base, h.CODIGO, h.DESCRIPCION_HAM))
        if misma_base and not solo_misma_base:
            p += 15
        if h.CODIGO in ya_usados:
            p -= 10
        if p > puntaje:
            mejor, puntaje = h.CODIGO, p
    return (mejor, min(puntaje, 100)) if puntaje >= max(60, piso) else (None, 0)


COLUMNAS_CMP = ["FILA_ANALISIS", "CONTRATO", "CODIGO", "DESCRIPCION", "TARIFA_ANEXO",
                "TARIFA_HAM", "CODIGO_HAM_SUGERIDO", "ACCION", "RESULTADO"]


def comparar_anexo_vs_ham(analisis: pd.DataFrame, tabla: pd.DataFrame, contratos: list,
                          base=None, usados: set = None, incluir_sobrantes: bool = True) -> pd.DataFrame:
    """Qué falta en HAM, qué tarifa está distinta y qué hay en HAM que no está en el anexo."""
    from core.utils import redondear
    filas = []
    ham = {(r.CONTRATO, r.CODIGO): r for r in tabla.itertuples()}
    if usados is None:
        usados = set()
    for con in contratos:
        tabla_con = tabla[(tabla.CONTRATO == con) | (tabla.CONTRATO == "*")]
        for idx, r in analisis.iterrows():
            cod = texto(r.CODIGO_FINAL).upper()
            if not cod:
                filas.append({"FILA_ANALISIS": idx, "CONTRATO": con, "CODIGO": "", "DESCRIPCION": r.DESCRIPCION_ANEXO,
                              "TARIFA_ANEXO": r.TARIFA_REDONDEADA, "TARIFA_HAM": None, "CODIGO_HAM_SUGERIDO": None,
                              "ACCION": "REVISAR", "RESULTADO": "Ítem del anexo sin código vigente: definir código"})
                continue
            h = ham.get((con, cod)) or ham.get(("*", cod))
            h_key = (con, cod) if (con, cod) in ham else ("*", cod)
            sugerido, pje = None, 0
            if h is None:
                res = "FALTA EN HAM (parametrizar)"
            elif h.TARIFA_HAM is None or r.TARIFA_REDONDEADA is None:
                res = "SIN TARIFA PARA COMPARAR"
            elif abs(redondear(h.TARIFA_HAM) - r.TARIFA_REDONDEADA) <= 1:
                res = "OK"
                usados.add(h_key)
            else:
                res = "TARIFA DISTINTA (actualizar HAM)"
            usados_con = {u[1] for u in usados if u[0] in (con, "*")}
            if res != "OK":
                sugerido, pje = _codigo_ham_equivalente(r, tabla_con, usados_con, base)
            else:
                # Aunque cruce, ¿hay en HAM un subcódigo/paquete del mismo código que describa mejor el ítem?
                from core.homologar import similitud
                actual = similitud(r.DESCRIPCION_ANEXO, _desc_completa(base, cod, h.DESCRIPCION_HAM))
                sugerido, pje = _codigo_ham_equivalente(r, tabla_con, usados_con, base, solo_misma_base=True,
                                                        piso=max(80, actual + 10))
            if sugerido:
                res = f"YA EXISTE EN HAM COMO {sugerido} (misma tarifa): usar ese código"
                usados.add((con, sugerido) if (con, sugerido) in ham else ("*", sugerido))
            filas.append({"FILA_ANALISIS": idx, "CONTRATO": con, "CODIGO": cod, "DESCRIPCION": r.DESCRIPCION_ANEXO,
                          "TARIFA_ANEXO": r.TARIFA_REDONDEADA, "TARIFA_HAM": None if h is None else h.TARIFA_HAM,
                          "CODIGO_HAM_SUGERIDO": sugerido, "ACCION": _accion(res), "RESULTADO": res})
            if h is not None and res == "OK":
                usados.add(h_key)
    if incluir_sobrantes:
        filas.extend(_sobrantes_ham(ham, usados, contratos, base))
    return pd.DataFrame(filas, columns=COLUMNAS_CMP)


def _sobrantes_ham(ham: dict, usados: set, contratos: list, base=None) -> list:
    out = []
    for (con, cod), h in ham.items():
        if (con in contratos or con == "*") and (con, cod) not in usados:
            nota = "Está en HAM pero no en el anexo: sobra"
            if base is not None:
                from core.homologar import resolver_codigo, VIGENTE
                rv = resolver_codigo(base, cod)
                if rv["estado_codigo"] not in (VIGENTE,) and rv["codigo_vigente"] != cod:
                    nota = f"Está en HAM, no en el anexo y además no está vigente (vigente: {rv['codigo_vigente'] or 'eliminado'})"
            out.append({"FILA_ANALISIS": None, "CONTRATO": con, "CODIGO": cod, "DESCRIPCION": h.DESCRIPCION_HAM,
                        "TARIFA_ANEXO": None, "TARIFA_HAM": h.TARIFA_HAM, "CODIGO_HAM_SUGERIDO": None,
                        "ACCION": "ELIMINAR", "RESULTADO": nota})
    return out


def iterar_comparacion_ham(analisis_iter, tabla: pd.DataFrame, contratos: list, base=None):
    """Yield bloques del cruce HAM sin acumular todo en memoria."""
    usados = set()
    for analisis in analisis_iter:
        cmp_ = comparar_anexo_vs_ham(analisis, tabla, contratos, base,
                                     usados=usados, incluir_sobrantes=False)
        if not cmp_.empty:
            yield cmp_
    ham = {(r.CONTRATO, r.CODIGO): r for r in tabla.itertuples()}
    sobrantes = _sobrantes_ham(ham, usados, contratos, base)
    if sobrantes:
        yield pd.DataFrame(sobrantes, columns=COLUMNAS_CMP)


ACCIONES = ["OK", "USAR CÓDIGO HAM", "PARAMETRIZAR", "ACTUALIZAR TARIFA", "ELIMINAR", "REVISAR"]


def _accion(res: str) -> str:
    if res == "OK":
        return "OK"
    if res.startswith("YA EXISTE EN HAM"):
        return "USAR CÓDIGO HAM"
    if res.startswith("FALTA EN HAM"):
        return "PARAMETRIZAR"
    if res.startswith("TARIFA DISTINTA"):
        return "ACTUALIZAR TARIFA"
    return "REVISAR"


def aplicar_codigos_ham(analisis: pd.DataFrame, comparativo: pd.DataFrame, tabla: pd.DataFrame) -> pd.DataFrame:
    """Usa en CODIGO_FINAL el código que ya existe en HAM con la misma tarifa (si es igual en todos los contratos)."""
    a = analisis.copy()
    info = {r.CODIGO: r for r in tabla.itertuples()}
    tipos = {"CUPS": "CUPS", "SUBCODIGOS": "SUBCODIGOS", "PAQUETE": "PAQUETE", "CUMS": "CUMS",
             "APOYO LOGISTICO": "APOYO_LOGISTICO", "INSUMOS": "INSUMOS_DISPOSITIVOS"}
    sug = comparativo.dropna(subset=["CODIGO_HAM_SUGERIDO", "FILA_ANALISIS"])
    for fila, g in sug.groupby("FILA_ANALISIS"):
        cods = set(g.CODIGO_HAM_SUGERIDO)
        if len(cods) != 1:
            continue
        i, nuevo = int(fila), cods.pop()
        a.at[i, "OBSERVACION"] = f"{a.at[i, 'OBSERVACION']} | Se usa código HAM existente {nuevo} (antes {a.at[i, 'CODIGO_FINAL']})".strip(" |")
        a.at[i, "CODIGO_FINAL"] = nuevo
        h = info.get(nuevo)
        if h is not None:
            a.at[i, "DESCRIPCION_HAM"] = h.DESCRIPCION_HAM
            a.at[i, "TIPO"] = tipos.get(norm_texto(h.TIPO_HAM), a.at[i, "TIPO"])
        a.at[i, "ESTADO_CODIGO"] = "CODIGO HAM EXISTENTE"
    return a
