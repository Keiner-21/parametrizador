# AGENTS.md

## Qué es y cómo correrlo
- App local en **Streamlit** (Python) para parametrizar anexos tarifarios de salud (EPS/IPS) y generar `17.ANEX_*.xlsx`.
- Ejecutar: `streamlit run app.py` (Windows: `iniciar.bat` / `iniciar_app.bat`; usan `.venv\Scripts\python.exe`).
- Dependencias: `pip install -r requirements.txt` (ver `requirements.txt`). Config/runtime en `config.py` (`.env` opcional: claves IA e INVIMA).

## Verificación
- No hay comandos de lint/typecheck/tests configurados en el repo. Verifica cambios ejecutando la app y probando el flujo/pestaña afectado; para chequeo rápido de sintaxis: `python -m py_compile <archivo.py>`.

## Arquitectura (flujo real)
- `app.py`: UI Streamlit (pestañas Bases, Contratos, Parametrizar, Glosas, Buscador, INVIMA, Agente IA) y orquestación.
- `core/anexo.py`: lee anexos Excel/CSV de formato libre, detecta encabezado/columnas (`codigo/descripcion/tarifa`) y extrae ítems.
- `core/base.py`: construye/carga la base de conocimiento desde `data/LIBRO_GENERAL_BUSCADOR_CODIGOS.xlsx` (hojas definidas en `HOJAS`) a caché parquet en `data/base_cache/`; `Base` arma índices en memoria. Puede actualizar una base individual (`actualizar_componente`) validando su “firma”.
- `core/homologar.py`: resuelve código vigente/homólogo/tipo contra la base (traza CUPS 2021-2025, traza Ministerio, maestros servicios/subcódigos/CUMS/insumos/paquetes/apoyos) y sugiere por descripción (`rapidfuzz`).
- `core/motor.py`: analiza ítems (`analizar`/`reaplicar_codigos`), arma `17.ANEX` y exporta Excel con formato/validaciones; define columnas clave `COLS_ANALISIS` y usa `config.COLUMNAS_17ANEX`.
- `core/ham.py`: lee reporte HAM “servicios por contratos”, normaliza a tabla por (contrato,código) y compara vs anexo (`comparar_anexo_vs_ham`).
- `core/glosas.py`, `core/contratos.py`, `core/equivalencias.py`, `core/invima.py`, `core/ia.py`: glosas (causa/responsable), matriz de contratos/otrosí, correcciones aprendidas persistidas, consulta INVIMA (datos.gov.co/Socrata), y agente Claude/ChatGPT.

## Convenciones y gotchas del repo
- Dominio/columnas en español y con tildes (ej. `DESCRIPCION`, `NIT_PRESTADOR`); preserva nombres/semántica existentes al tocar mapeos o exportes.
- Normaliza siempre con `core.utils` (`norm_codigo`, `norm_texto`, `parse_pesos`, `redondear`, `limpiar_nit`); la lógica de cruce depende de estas normalizaciones (códigos 5/6 dígitos, tarifas en pesos, redondeo estilo Excel).
- Si cambias columnas/estados del análisis o del 17.ANEX, mantén sincronizados: `config.COLUMNAS_17ANEX`/listas, `core.motor` (`COLS_ANALISIS`, `armar_17anex`, `exportar_excel`, `resumen`), y la UI en `app.py`.
- Datos pesados/locales: `data/LIBRO_GENERAL_BUSCADOR_CODIGOS.xlsx` y `data/base_cache/` son locales (ver `.gitignore`); `salidas/` contiene XLSX generados. `data/equivalencias.csv` es memoria de correcciones (clave por NIT+código+descripción normalizados).
- La detección de columnas HAM/anexo es heurística; no asumas un único formato. La IA solo debe elegir códigos candidatos de la base (ver `core/ia.py`); no enviar datos sensibles de pacientes a IA.
- No hay reglas Cursor/Copilot (`.cursor/rules/`, `.cursorrules`, `.github/copilot-instructions.md`) ni `AGENTS.md` previo.
