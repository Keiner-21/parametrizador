"""Funciones de limpieza: códigos, textos y valores en pesos."""
import math
import re
import unicodedata
from decimal import Decimal, ROUND_HALF_UP

_RE_PUNTOS = re.compile(r"^\d{2}\.\d\.\d\.\d{2}$")       # 89.0.2.08
_RE_CODIGO = re.compile(r"^[A-Z0-9][A-Z0-9\-]{1,24}$")      # sin espacios
_RE_CONTRATO = re.compile(r"\d{5}[SC]\d{6,9}-\d{2}")


def texto(v) -> str:
    """Convierte cualquier valor a texto limpio (sin espacios raros)."""
    if v is None:
        return ""
    if isinstance(v, float):
        if math.isnan(v):
            return ""
        if v.is_integer():
            v = int(v)
    s = str(v).replace("\xa0", " ").replace("​", "").replace("\ufeff", "").strip()
    return "" if s.lower() in ("nan", "none") else s


def norm_texto(v) -> str:
    """Mayúsculas, sin tildes ni signos, espacios simples. Para comparar descripciones."""
    s = unicodedata.normalize("NFKD", texto(v))
    s = "".join(c for c in s if not unicodedata.combining(c)).upper()
    s = re.sub(r"[^A-Z0-9Ñ ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def norm_codigo(v) -> str:
    """Normaliza un código: quita espacios/puntos, mayúsculas y completa a 6 dígitos."""
    s = texto(v).upper().replace(" ", "")
    if not s:
        return ""
    if s.endswith(".0") and s[:-2].isdigit():
        s = s[:-2]
    if _RE_PUNTOS.match(s):
        s = s.replace(".", "")
    if s.isdigit() and len(s) == 5:
        s = s.zfill(6)
    return s


def es_codigo(v) -> bool:
    s = texto(v).upper()
    return bool(s) and " " not in s and bool(_RE_CODIGO.match(s))


def base_numerica(codigo: str) -> str:
    """'890208NSP' -> '890208' (primeros 6 dígitos), si aplica."""
    m = re.match(r"^(\d{6})", codigo or "")
    return m.group(1) if m else ""


def parse_pesos(v):
    """'$ 72.800' -> 72800.0 ; '45943,75' -> 45943.75 ; 'PROPIA' -> None."""
    if v is None:
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return None if (isinstance(v, float) and math.isnan(v)) else float(v)
    s = texto(v).replace("$", "").replace("COP", "").replace(" ", "")
    if not s or not re.search(r"\d", s):
        return None
    s = re.sub(r"[^0-9.,\-]", "", s)
    if "." in s and "," in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        partes = s.split(",")
        s = s.replace(",", ".") if len(partes) == 2 and len(partes[1]) <= 2 else s.replace(",", "")
    elif s.count(".") >= 1:
        partes = s.split(".")
        if all(len(p) == 3 for p in partes[1:]) and len(partes) > 1 and len(partes[-1]) == 3:
            s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def redondear(v, decimales: int = 0):
    """Redondeo igual al REDONDEAR de Excel (0,5 sube)."""
    if v is None:
        return None
    q = Decimal(1).scaleb(-decimales)
    r = Decimal(str(v)).quantize(q, rounding=ROUND_HALF_UP)
    return int(r) if decimales == 0 else float(r)


def contratos_en_texto(s: str) -> list:
    return list(dict.fromkeys(_RE_CONTRATO.findall(s.upper() if s else "")))


def limpiar_nit(v: str) -> str:
    """Extrae solo los dígitos del NIT/cédula sin puntos, espacios ni dígito de verificación (-DV)."""
    s = texto(v).split(".")[0] if re.match(r"^\d+\.0+$", texto(v)) else texto(v)
    s = s.split("-")[0]
    return re.sub(r"[^0-9]", "", s)


def nit_en_texto(s: str) -> str:
    if not s:
        return ""
    m = re.search(r"(?<!\d)(\d{3}\.\d{3}\.\d{3}(?:-\d)?|\d{6,10}-\d|8\d{8}|9\d{8})(?!\d)", s)
    return limpiar_nit(m.group(1)) if m else ""


def nombre_archivo_seguro(s: str) -> str:
    s = norm_texto(s).replace(" ", "_")
    return re.sub(r"_+", "_", s).strip("_")
