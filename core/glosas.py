"""Análisis de glosas: por qué el cliente glosó y a quién le toca corregir."""
from io import BytesIO

import pandas as pd

from core.anexo import leer_libro, detectar_encabezado, tabla_con_encabezado
from core.homologar import resolver_codigo
from core.utils import texto, norm_codigo, norm_texto, parse_pesos, redondear, contratos_en_texto

# Causas (de la más útil a la menos)
C_VARIAS = "FACTURÓ VARIAS SESIONES EN UNA SOLA UNIDAD"
C_MAYOR = "COBRÓ MÁS DE LO PACTADO"
C_HAM_DESACT = "TARIFA EN HAM DISTINTA AL ANEXO"
C_FALTA_HAM = "CONTRATADO EN EL ANEXO PERO NO PARAMETRIZADO EN HAM"
C_COD_VIEJO = "RADICÓ CON CÓDIGO NO VIGENTE"
C_NO_CONTRATADO = "CÓDIGO NO CONTRATADO"
C_TARIFA_OK = "TARIFA CORRECTA (revisar glosa)"
C_SIN_DATO = "SIN DATOS SUFICIENTES"

ACCION = {
    C_VARIAS: ("PRESTADOR", "La glosa procede: debe facturar la cantidad real de sesiones con la tarifa unitaria."),
    C_MAYOR: ("PRESTADOR", "La glosa procede: el valor facturado supera la tarifa pactada."),
    C_HAM_DESACT: ("PARAMETRIZACIÓN", "Actualizar la tarifa en HAM según el anexo vigente."),
    C_FALTA_HAM: ("PARAMETRIZACIÓN", "Parametrizar el código en HAM para este contrato."),
    C_COD_VIEJO: ("PRESTADOR", "Debe radicar con el código vigente (o parametrizar la equivalencia si se acordó)."),
    C_NO_CONTRATADO: ("PRESTADOR", "La glosa procede: el código no está en el anexo tarifario."),
    C_TARIFA_OK: ("CUENTAS MÉDICAS", "El valor coincide con lo pactado: revisar si la glosa debe levantarse."),
    C_SIN_DATO: ("REVISAR", "Revisar manualmente."),
}

COLS = {  # reporte de glosas del cliente -> nombres internos
    "contrato": ("contrato", "m1_numero_contrato"),
    "codigo": ("codigo_servicio",),
    "descripcion": ("descripcion",),
    "cantidad": ("cantidad",),
    "valor_unitario": ("valor_unitario",),
    "valor_glosa": ("valor_total_glosa", "Valor Glosa Actual"),
    "factura": ("numero_factura",),
    "fecha": ("fecha_radicacion",),
    "estado_glosa": ("estado_glosa",),
    "tipo_glosa": ("tipo_glosa",),
    "tarifa_cliente": ("m1_tarifa", "Valor Base Antes"),
}


def leer_glosas(archivo) -> pd.DataFrame:
    hojas = leer_libro(archivo)
    nombre = max(hojas, key=lambda k: len(hojas[k]))
    df = hojas[nombre]
    t = tabla_con_encabezado(df, detectar_encabezado(df))
    out = pd.DataFrame(index=t.index)
    for interno, opciones in COLS.items():
        col = next((c for c in opciones if c in t.columns), None)
        out[interno] = t[col] if col else None
    out["contrato"] = out["contrato"].map(lambda v: (contratos_en_texto(texto(v)) or [texto(v).upper()])[0])
    return out


def _tarifas_anexo(analisis: pd.DataFrame) -> dict:
    """código (del anexo o vigente) -> lista de tarifas pactadas."""
    d = {}
    for r in analisis.itertuples():
        for c in {norm_codigo(r.CODIGO_ANEXO).upper(), texto(r.CODIGO_FINAL).upper()}:
            if c and r.TARIFA_REDONDEADA is not None:
                d.setdefault(c, set()).add(r.TARIFA_REDONDEADA)
    return d


def clasificar(base, glosas: pd.DataFrame, analisis: pd.DataFrame, idx_ham: dict) -> pd.DataFrame:
    anexo = _tarifas_anexo(analisis) if analisis is not None else {}
    idx_ham = idx_ham or {}
    cache = {}
    filas = []
    for r in glosas.itertuples():
        cod = norm_codigo(r.codigo).upper()
        con = texto(r.contrato).upper()
        vu = parse_pesos(r.valor_unitario)
        cant = parse_pesos(r.cantidad) or 1
        if cod not in cache:
            cache[cod] = resolver_codigo(base, cod)
        res = cache[cod]
        vig = (res.get("codigo_vigente") or "").upper()
        t_ham = idx_ham.get((con, cod))
        t_ham_vig = idx_ham.get((con, vig)) if vig else None
        t_anexo = anexo.get(cod) or anexo.get(vig) or set()
        t_ref = t_ham if t_ham is not None else (min(t_anexo) if t_anexo else parse_pesos(r.tarifa_cliente))
        causa, veces = C_SIN_DATO, None
        if (con, cod) in idx_ham or t_anexo:
            if (con, cod) not in idx_ham and t_anexo:
                causa = C_FALTA_HAM if (con, vig) not in idx_ham else C_COD_VIEJO
            elif t_ham is not None and t_anexo and all(abs(redondear(t_ham) - a) > 1 for a in t_anexo):
                causa = C_HAM_DESACT
            elif vu is not None and t_ref:
                k = vu / t_ref
                if abs(k - round(k)) < 0.01 and round(k) >= 2:
                    causa, veces = C_VARIAS, int(round(k))
                elif vu > t_ref + 1:
                    causa = C_MAYOR
                else:
                    causa = C_TARIFA_OK
        elif vig and vig != cod and ((con, vig) in idx_ham or anexo.get(vig)):
            causa = C_COD_VIEJO
        else:
            causa = C_NO_CONTRATADO
        resp, accion = ACCION[causa]
        filas.append({
            "FACTURA": texto(r.factura), "FECHA_RADICACION": texto(r.fecha)[:10], "CONTRATO": con,
            "CODIGO_RADICADO": cod, "DESCRIPCION": texto(r.descripcion), "CANTIDAD": cant,
            "VALOR_UNITARIO_FACTURADO": vu, "TARIFA_ANEXO": min(t_anexo) if t_anexo else None,
            "TARIFA_HAM": t_ham, "CODIGO_VIGENTE": vig, "ESTADO_CODIGO": res.get("estado_codigo"),
            "SESIONES_EN_1_UNIDAD": veces, "VALOR_GLOSA": parse_pesos(r.valor_glosa), "ESTADO_GLOSA": texto(r.estado_glosa),
            "CAUSA": causa, "RESPONSABLE": resp, "ACCION": accion,
        })
    return pd.DataFrame(filas)


def resumir(det: pd.DataFrame):
    por_causa = (det.groupby(["CAUSA", "RESPONSABLE"], dropna=False)
                 .agg(GLOSAS=("CAUSA", "size"), VALOR_GLOSADO=("VALOR_GLOSA", "sum"))
                 .reset_index().sort_values("VALOR_GLOSADO", ascending=False))
    por_codigo = (det.groupby(["CONTRATO", "CODIGO_RADICADO", "CAUSA", "RESPONSABLE"], dropna=False)
                  .agg(DESCRIPCION=("DESCRIPCION", "first"), GLOSAS=("CAUSA", "size"),
                       VALOR_GLOSADO=("VALOR_GLOSA", "sum"), TARIFA_ANEXO=("TARIFA_ANEXO", "first"),
                       TARIFA_HAM=("TARIFA_HAM", "first"), CODIGO_VIGENTE=("CODIGO_VIGENTE", "first"),
                       SESIONES_MAS_COMUN=("SESIONES_EN_1_UNIDAD", lambda s: s.mode().iloc[0] if s.notna().any() else None),
                       ACCION=("ACCION", "first"))
                  .reset_index().sort_values("VALOR_GLOSADO", ascending=False))
    return por_causa, por_codigo


def exportar(det, por_causa, por_codigo, encabezado: dict) -> bytes:
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    buf = BytesIO()
    fila_causas = len(encabezado) + 3
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        pd.DataFrame(list(encabezado.items()), columns=["DATO", "VALOR"]).to_excel(
            xw, sheet_name="RESUMEN", index=False)
        por_causa.to_excel(xw, sheet_name="RESUMEN", index=False, startrow=fila_causas)
        por_codigo.to_excel(xw, sheet_name="POR_CODIGO", index=False)
        det.to_excel(xw, sheet_name="DETALLE", index=False)
        azul = PatternFill("solid", fgColor="1F4E78")
        for ws in xw.book.worksheets:
            filas_titulo = [1, fila_causas + 1] if ws.title == "RESUMEN" else [1]
            for f in filas_titulo:
                for c in ws[f]:
                    if c.value is not None:
                        c.font = Font(bold=True, color="FFFFFF")
                        c.fill = azul
            for j in range(1, ws.max_column + 1):
                ws.column_dimensions[get_column_letter(j)].width = 24
            if ws.title != "RESUMEN":
                ws.freeze_panes = "A2"
                ws.auto_filter.ref = ws.dimensions
    return buf.getvalue()
