"""Base de conocimiento: se construye UNA vez desde el LIBRO GENERAL BUSCADOR CODIGOS
y se guarda en caché (parquet) para que la app cargue en segundos."""
import json
import time
from pathlib import Path

import pandas as pd

from config import CACHE_DIR
from core.utils import norm_codigo, norm_texto, texto, es_codigo

# hoja del libro -> nombre en caché
HOJAS = {
    "Trazabilidad_BD": "traza",
    "TRAZA MINISTERIO": "traza_min",
    "PEGAR SERVICIOS": "servicios",
    "PEGAR SUBCODIGOS": "subcodigos",
    "PEGAR MEDICAMENTOS": "medicamentos",
    "PEGAR INSUMOS": "insumos",
    "PEGAR PAQUETES": "paquetes",
    "PEGAR APOYOS": "apoyos",
    "SHEET": "contratos",
}


def _leer_hoja(ws) -> pd.DataFrame:
    filas = [["" if c is None else str(c) for c in r] for r in ws.iter_rows(values_only=True)]
    ancho = max((len(r) for r in filas), default=0)
    filas = [r + [""] * (ancho - len(r)) for r in filas]
    return pd.DataFrame(filas, columns=[f"c{i}" for i in range(ancho)])


# Descripción de cada base y cómo reconocer su archivo (fila, columna, texto esperado)
COMPONENTES = {
    "traza": {"nombre": "Trazabilidad CUPS 2021-2025 (Trazabilidad_BD)", "firma": [(1, 1, "CODIGO 0"), (1, 24, "CODIGO 1 2024")]},
    "traza_min": {"nombre": "Traza Ministerio 2014-2026", "firma": [(0, 0, "ANO A")]},
    "servicios": {"nombre": "Maestro de servicios HAM (PEGAR SERVICIOS)", "firma": [(0, 0, "CODIGO"), (0, 1, "DESCRIPCION")]},
    "subcodigos": {"nombre": "Subcódigos HAM (PEGAR SUBCODIGOS)", "firma": [(0, 0, "CODIGO BASE")]},
    "medicamentos": {"nombre": "Medicamentos / CUMS (PEGAR MEDICAMENTOS)", "firma": [(0, 0, "CODIGO"), (0, 7, "EXPEDIENTE")]},
    "insumos": {"nombre": "Insumos y dispositivos (PEGAR INSUMOS)", "firma": [(0, 0, "CODIGO"), (0, 1, "DESCRIPCION")]},
    "paquetes": {"nombre": "Paquetes HAM (PEGAR PAQUETES)", "firma": [(0, 0, "PACKAGE")]},
    "apoyos": {"nombre": "Apoyos logísticos (PEGAR APOYOS)", "firma": [(0, 0, "ID"), (0, 1, "CODIGO")]},
    "contratos": {"nombre": "Matriz de contratos activos (SHEET)", "firma": [("buscar", "NUMERO_CONTRATO")]},
}


def _meta() -> dict:
    p = CACHE_DIR / "meta.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _guardar_meta(meta: dict):
    (CACHE_DIR / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")


def _registrar(meta, nombre, filas, origen):
    meta.setdefault("componentes", {})[nombre] = {"filas": int(filas), "origen": origen,
                                                  "fecha": time.strftime("%Y-%m-%d %H:%M")}


def construir_cache(libro: Path, progreso=None) -> None:
    """Lee el libro completo (1-3 min) y guarda cada hoja útil en data/base_cache."""
    import openpyxl
    libro = Path(libro)
    wb = openpyxl.load_workbook(libro, read_only=True, data_only=True)
    faltan = [h for h in HOJAS if h not in wb.sheetnames]
    if faltan:
        raise ValueError(f"Al libro le faltan estas hojas: {faltan}")
    meta = _meta()
    for i, (hoja, nombre) in enumerate(HOJAS.items(), 1):
        if progreso:
            progreso(i / len(HOJAS), f"Leyendo hoja {hoja}…")
        df = _leer_hoja(wb[hoja])
        df.to_parquet(CACHE_DIR / f"{nombre}.parquet")
        _registrar(meta, nombre, len(df), f"Libro: {libro.name} / {hoja}")
    wb.close()
    meta.update({"libro": str(libro), "mtime": libro.stat().st_mtime, "creado": time.ctime()})
    _guardar_meta(meta)


def validar_componente(nombre: str, df: pd.DataFrame) -> str:
    """'' si el archivo tiene la forma esperada; si no, el motivo."""
    for regla in COMPONENTES[nombre]["firma"]:
        if regla[0] == "buscar":
            if not df.head(15).apply(lambda col: col.map(norm_texto).eq(norm_texto(regla[1]))).any().any():
                return f"No encontré la columna '{regla[1]}' en las primeras filas."
            continue
        f, c, esperado = regla
        real = norm_texto(df.iat[f, c]) if f < len(df) and c < df.shape[1] else ""
        if esperado not in real:
            return f"En la fila {f + 1}, columna {c + 1} esperaba '{esperado}' y encontré '{real or 'vacío'}'."
    return ""


def actualizar_componente(nombre: str, archivo, hoja: str = None) -> int:
    """Reemplaza UNA base (ej. un export nuevo de servicios de HAM). Devuelve filas cargadas."""
    import openpyxl
    nombre_arch = getattr(archivo, "name", str(archivo))
    if str(nombre_arch).lower().endswith(".csv"):
        df = pd.read_csv(archivo, header=None, dtype=str, sep=None, engine="python").fillna("")
        df.columns = [f"c{i}" for i in range(df.shape[1])]
    else:
        wb = openpyxl.load_workbook(archivo, read_only=True, data_only=True)
        if hoja is None:
            # la hoja con el mismo nombre del libro general, o la primera
            hoja = next((h for h, n in HOJAS.items() if n == nombre and h in wb.sheetnames), wb.sheetnames[0])
        df = _leer_hoja(wb[hoja])
        wb.close()
    error = validar_componente(nombre, df)
    if error:
        raise ValueError(f"El archivo no parece de '{COMPONENTES[nombre]['nombre']}'. {error}")
    df.to_parquet(CACHE_DIR / f"{nombre}.parquet")
    meta = _meta()
    _registrar(meta, nombre, len(df), f"Archivo: {nombre_arch}")
    meta["creado"] = time.ctime()
    _guardar_meta(meta)
    return len(df)


def estado_bases() -> pd.DataFrame:
    comp = _meta().get("componentes", {})
    filas = []
    for n, d in COMPONENTES.items():
        m = comp.get(n, {})
        existe = (CACHE_DIR / f"{n}.parquet").exists()
        filas.append({"BASE": d["nombre"], "CLAVE": n, "CARGADA": "SÍ" if existe else "NO",
                      "FILAS": m.get("filas"), "ACTUALIZADA": m.get("fecha"), "ORIGEN": m.get("origen")})
    return pd.DataFrame(filas)


def info_cache() -> dict:
    return _meta()


def cache_desactualizada(libro: Path) -> bool:
    meta = info_cache()
    if not meta or not all((CACHE_DIR / f"{n}.parquet").exists() for n in HOJAS.values()):
        return True
    libro = Path(libro)
    return libro.exists() and abs(libro.stat().st_mtime - meta.get("mtime", 0)) > 1


class Base:
    """Índices en memoria para buscar códigos rápido."""

    def __init__(self):
        L = {n: pd.read_parquet(CACHE_DIR / f"{n}.parquet") for n in HOJAS.values()}
        self._traza(L["traza"])
        self._traza_min(L["traza_min"])
        self._maestros(L)
        self._contratos(L["contratos"])
        self._indice_descripciones()

    # ---------- Trazabilidad 2021 -> 2025 ----------
    def _traza(self, t):
        t = t.iloc[2:].reset_index(drop=True)
        df = pd.DataFrame({
            "k2021": t["c1"].map(norm_codigo),
            "k2022": t["c7"].map(norm_codigo),
            "k2022b": t["c6"].map(norm_codigo),
            "k2023": t["c13"].map(norm_codigo),
            "k2024": t["c19"].map(norm_codigo),
            "v2025": t["c24"].map(texto),
            "desc2025": t["c25"].map(texto),
            "cob2025": t["c27"].map(texto),
            "capitulo": t["c28"].map(texto),
            "desc2021": t["c2"].map(texto),
            "soat": t["c34"].map(texto),
        })
        df["k2025"] = df["v2025"].map(lambda v: norm_codigo(v) if es_codigo(v) else "")
        self.traza = df
        self.idx_2025 = {}
        self.idx_antes = {}
        for i, r in df.iterrows():
            if r.k2025:
                self.idx_2025.setdefault(r.k2025, []).append(i)
            for col in ("k2024", "k2023", "k2022", "k2022b", "k2021"):
                c = r[col]
                if c and es_codigo(c):
                    self.idx_antes.setdefault(c, set()).add(i)

    # ---------- Traza Ministerio (2014 -> 2026) ----------
    def _traza_min(self, t):
        t = t.iloc[1:]
        df = pd.DataFrame({
            "anio_a": pd.to_numeric(t["c0"], errors="coerce"),
            "cod_a": t["c1"].map(norm_codigo),
            "desc_a": t["c2"].map(texto),
            "modif": t["c3"].map(texto),
            "anio_b": pd.to_numeric(t["c4"], errors="coerce"),
            "cod_b": t["c5"].map(norm_codigo),
            "desc_b": t["c6"].map(texto),
            "vig2026": t["c7"].map(texto),
        }).reset_index(drop=True)
        self.traza_min = df
        self.idx_min = {}
        for i, c in df["cod_a"].items():
            if c:
                self.idx_min.setdefault(c, []).append(i)

    # ---------- Maestros HAM ----------
    def _maestros(self, L):
        s = L["servicios"].iloc[1:]
        self.servicios = {norm_codigo(r.c0): {"desc": texto(r.c1), "tipo": texto(r.c2),
                                               "cobertura": texto(r.c14), "activo": texto(r.c15)}
                          for r in s.itertuples() if texto(r.c0)}
        sc = L["subcodigos"].iloc[1:]
        self.subcodigos = {texto(r.c1).upper(): {"base": norm_codigo(r.c0), "desc": texto(r.c2),
                                                  "activo": texto(r.c3)}
                           for r in sc.itertuples() if texto(r.c1)}
        self.subs_por_base = {}
        for k, v in self.subcodigos.items():
            self.subs_por_base.setdefault(v["base"], []).append(k)
        m = L["medicamentos"].iloc[1:]
        self.medicamentos = {texto(r.c0).upper(): {"desc": texto(r.c1), "expediente": texto(r.c7),
                                                    "atc": texto(r.c8), "laboratorio": texto(r.c14),
                                                    "cobertura": texto(r.c2)}
                             for r in m.itertuples() if texto(r.c0)}
        ins = L["insumos"].iloc[1:]
        self.insumos = {texto(c).upper(): {"desc": texto(d), "cobertura": texto(cb)}
                        for c, d, cb in zip(ins["c0"], ins["c1"], ins["c13"]) if texto(c)}
        p = L["paquetes"].iloc[1:]
        self.paquetes = {}
        for r in p.itertuples():
            c = texto(r.c1).upper()
            if c and c not in self.paquetes:
                self.paquetes[c] = {"desc": texto(r.c2), "base": norm_codigo(r.c3)}
        a = L["apoyos"].iloc[1:]
        self.apoyos = {texto(r.c1).upper(): {"desc": texto(r.c2), "tipo": texto(r.c3)}
                       for r in a.itertuples() if texto(r.c1)}

    # ---------- Matriz de contratos (hoja SHEET) ----------
    def _contratos(self, s):
        fila_tit = s.index[s["c6"].eq("NIT")]
        h = int(fila_tit[0]) if len(fila_tit) else 6
        cols = [texto(c) or f"col{i}" for i, c in enumerate(s.iloc[h].tolist())]
        df = s.iloc[h + 1:].copy()
        df.columns = cols
        df = df[df["NIT"].map(texto) != ""]
        df["NIT"] = df["NIT"].map(lambda x: texto(x).split(".")[0])
        df["NUMERO_CONTRATO"] = df["NUMERO_CONTRATO"].map(lambda x: texto(x).upper())
        self.contratos = df.reset_index(drop=True)

    # ---------- Índice para buscar por descripción ----------
    def _indice_descripciones(self):
        filas = []
        vistos = set()
        for r in self.traza.itertuples():
            if r.k2025 and r.k2025 not in vistos:
                vistos.add(r.k2025)
                filas.append((r.k2025, r.desc2025, "CUPS"))
        for c, v in self.servicios.items():
            if c not in vistos:
                filas.append((c, v["desc"], "CUPS"))
        for c, v in self.subcodigos.items():
            filas.append((c, v["desc"], "SUBCODIGOS"))
        for c, v in self.apoyos.items():
            filas.append((c, v["desc"], "APOYO_LOGISTICO"))
        for c, v in self.paquetes.items():
            filas.append((c, v["desc"], "PAQUETE"))
        for c, v in self.medicamentos.items():
            filas.append((c, v.get("desc", ""), "CUMS"))
        for c, v in self.insumos.items():
            filas.append((c, v.get("desc", ""), "INSUMOS_DISPOSITIVOS"))
        self.desc_codigos = [f[0] for f in filas]
        self.desc_textos = [norm_texto(f[1]) for f in filas]
        self.desc_orig = [f[1] for f in filas]
        self.desc_tipos = [f[2] for f in filas]


_BASE = None


def obtener_base(forzar=False) -> Base:
    global _BASE
    if _BASE is None or forzar:
        _BASE = Base()
    return _BASE
