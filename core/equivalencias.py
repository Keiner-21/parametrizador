"""Equivalencias aprendidas: cuando corriges un código, la app lo recuerda para la próxima vez.
Se guardan en data/equivalencias.csv (puedes abrirlo en Excel)."""
from datetime import datetime

import pandas as pd

from config import DATA_DIR
from core.utils import norm_codigo, norm_texto, texto

ARCHIVO = DATA_DIR / "equivalencias.csv"
COLS = ["NIT", "CODIGO_PRESTADOR", "DESCRIPCION_PRESTADOR", "CODIGO_FINAL", "FECHA", "USUARIO"]


def cargar() -> pd.DataFrame:
    if ARCHIVO.exists():
        df = pd.read_csv(ARCHIVO, dtype=str).fillna("")
        for c in COLS:
            if c not in df.columns:
                df[c] = ""
        return df[COLS]
    return pd.DataFrame(columns=COLS)


def guardar(df: pd.DataFrame):
    df[COLS].to_csv(ARCHIVO, index=False, encoding="utf-8-sig")


def _clave(cod, desc):
    return f"{norm_codigo(cod).upper()}|{norm_texto(desc)[:150]}"


def indice(nit: str = "") -> dict:
    """{clave: codigo_final}. Las del mismo NIT ganan sobre las generales (NIT vacío)."""
    df = cargar()
    idx = {}
    grupos = [df[df.NIT == ""]] + ([df[df.NIT == str(nit)]] if nit else [])
    for g in grupos:  # las del NIT se cargan de últimas y sobrescriben
        for r in g.itertuples():
            idx[_clave(r.CODIGO_PRESTADOR, r.DESCRIPCION_PRESTADOR)] = r.CODIGO_FINAL
    return idx


def buscar(idx: dict, cod, desc) -> str:
    return idx.get(_clave(cod, desc), "")


def agregar(filas: list, nit: str = "", usuario: str = "") -> int:
    """filas: [(codigo_prestador, descripcion, codigo_final)]. Devuelve cuántas se guardaron."""
    df = cargar()
    nuevas = []
    claves = {(r.NIT, _clave(r.CODIGO_PRESTADOR, r.DESCRIPCION_PRESTADOR)) for r in df.itertuples()}
    for cod, desc, final in filas:
        if not texto(final):
            continue
        k = (str(nit or ""), _clave(cod, desc))
        if k in claves:
            df.loc[(df.NIT == k[0]) & (df.apply(lambda r: _clave(r.CODIGO_PRESTADOR, r.DESCRIPCION_PRESTADOR), axis=1) == k[1]),
                   "CODIGO_FINAL"] = texto(final)
            continue
        nuevas.append({"NIT": str(nit or ""), "CODIGO_PRESTADOR": texto(cod), "DESCRIPCION_PRESTADOR": texto(desc),
                       "CODIGO_FINAL": texto(final).upper(), "FECHA": datetime.now().strftime("%Y-%m-%d"),
                       "USUARIO": usuario})
    df = pd.concat([df, pd.DataFrame(nuevas, columns=COLS)], ignore_index=True)
    guardar(df)
    return len(nuevas)
