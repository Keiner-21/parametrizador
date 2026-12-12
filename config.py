"""Configuración general del Parametrizador."""
import os
from pathlib import Path

try:  # carga variables del archivo .env si existe
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except Exception:
    pass

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = DATA_DIR / "base_cache"
SALIDAS_DIR = BASE_DIR / "salidas"
for _d in (DATA_DIR, CACHE_DIR, SALIDAS_DIR):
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

# ---- INVIMA (datos abiertos datos.gov.co, API Socrata) ----
# IDs de datasets en https://www.datos.gov.co
INVIMA_DATASETS = {
    "CUM vigentes":   os.getenv("INVIMA_CUM_VIGENTES",  "i7cb-raxc"),
    "CUM vencidos":   os.getenv("INVIMA_CUM_VENCIDOS",  "i7cb-raxc"),  # mismo dataset, filtra por estado
    "Dispositivos":   os.getenv("INVIMA_DISPOSITIVOS",  "r8gb-wmi3"),
}
INVIMA_APP_TOKEN = os.getenv("SOCRATA_APP_TOKEN", "")

# ---- Inteligencia artificial ----
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "meta/muse-ember-1.1:free")
