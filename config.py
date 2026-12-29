"""Configuración general del Parametrizador."""
import os
from pathlib import Path

try:  # carga variables del archivo .env si existe
    from dotenv import load_dotenv
    _ENV_PATH = Path(__file__).resolve().parent / ".env"
    load_dotenv(_ENV_PATH, override=True)
except Exception:
    _ENV_PATH = Path(__file__).resolve().parent / ".env"

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = DATA_DIR / "base_cache"
SALIDAS_DIR = BASE_DIR / "salidas"
VOLUMEN_DIR = DATA_DIR / "volumen"
for _d in (DATA_DIR, CACHE_DIR, SALIDAS_DIR, VOLUMEN_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Libro buscador por defecto (cópialo a la carpeta data/)
LIBRO_DEFAULT = DATA_DIR / "LIBRO_GENERAL_BUSCADOR_CODIGOS.xlsx"

# ---- Formato del reporte final 17.ANEX (hoja "Tecnologías_") ----
COLUMNAS_17ANEX = [
    "NIT_PRESTADOR", "NOMBRE_PRESTADOR", "CONT_OTROSI", "N_CONTRATO",
    "REFERENTE_TARIFA", "PORCENTAJE_REFERENTE", "CODIGOS_PRESTADOR",
    "DESCRIPCION_PRESTADOR", "CANTIDAD", "TARIFA_PRESTADOR", "TIPO",
    "CODIGO_HAM", "DESCRIPCION_HAM", "TARIFA_HAM", "ESTADO",
]
LISTA_TIPOS = ["INSUMOS_DISPOSITIVOS", "CUPS", "SUBCODIGOS", "APOYO_LOGISTICO",
               "CUMS", "SUBGRUPO_REPS", "PAQUETE"]
LISTA_CONT_OTROSI = ["CONTRATO", "OTROSI"]
LISTA_REFERENTES = ["SOAT", "ISS", "SMLDV", "SMLMV", "UVB", "UPC", "PROPIAS"]

# ---- Reglas ----
UMBRAL_SIMILITUD_OK = 80      # % de parecido entre descripción del prestador y la de HAM
UMBRAL_SUGERENCIA = 70        # % mínimo para sugerir un código por descripción
TOLERANCIA_TARIFA = 1         # pesos de diferencia permitidos entre tarifa anexo y HAM

# ---- Capacidad y rendimiento ----
CAPACIDAD_MAX_TECNOLOGIAS = 5_000_000
LIMITE_FILAS_HOJA_EXCEL = 1_048_576
UMBRAL_VOLUMEN = 100_000      # a partir de aquí se procesa por bloques (sin cargar todo en RAM)
CHUNK_TECNOLOGIAS = 50_000
MAX_FILAS_VISTA = 2_000
MAX_FILAS_EDITOR = 500
MAX_FILAS_ESTILO_EXCEL = 5_000
DIAGNOSTICO_ARCHIVO = DATA_DIR / "diagnostico.jsonl"
DIAGNOSTICO_TEXTO = DATA_DIR / "diagnostico.log"

# ---- INVIMA (datos abiertos datos.gov.co, API Socrata) ----
# IDs de datasets en https://www.datos.gov.co
INVIMA_DATASETS = {
    "CUM vigentes":   os.getenv("INVIMA_CUM_VIGENTES",  "i7cb-raxc"),
    "CUM vencidos":   os.getenv("INVIMA_CUM_VENCIDOS",  "i7cb-raxc"),  # mismo dataset, filtra por estado
    "Dispositivos":   os.getenv("INVIMA_DISPOSITIVOS",  "r8gb-wmi3"),
}
INVIMA_APP_TOKEN = os.getenv("SOCRATA_APP_TOKEN", "")

# ---- Inteligencia artificial (OpenRouter / NVIDIA NIM) ----
def _get_cfg(key: str, default: str = "") -> str:
    val = os.getenv(key, "").strip()
    if val:
        return val
    try:
        import streamlit as st
        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return default


OPENROUTER_API_KEY = _get_cfg("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = _get_cfg("OPENROUTER_MODEL", "meta/muse-ember-1.1:free")
NVIDIA_API_KEY = _get_cfg("NVIDIA_API_KEY", "")
NVIDIA_MODEL = _get_cfg("NVIDIA_MODEL", "z-ai/glm-5.3-flash")


def recargar_ia():
    """Relee .env y st.secrets para reflejar cambios de claves/modelos sin reiniciar."""
    global OPENROUTER_API_KEY, OPENROUTER_MODEL, NVIDIA_API_KEY, NVIDIA_MODEL
    try:
        from dotenv import load_dotenv
        load_dotenv(_ENV_PATH, override=True)
    except Exception:
        pass
    OPENROUTER_API_KEY = _get_cfg("OPENROUTER_API_KEY", "")
    OPENROUTER_MODEL = _get_cfg("OPENROUTER_MODEL", "meta/muse-ember-1.1:free") or "meta/muse-ember-1.1:free"
    NVIDIA_API_KEY = _get_cfg("NVIDIA_API_KEY", "")
    NVIDIA_MODEL = _get_cfg("NVIDIA_MODEL", "z-ai/glm-5.3-flash") or "z-ai/glm-5.3-flash"
