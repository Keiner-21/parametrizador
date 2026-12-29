# 🩺 Parametrizador de anexos tarifarios

App web local que hace el mismo ejercicio que haces en Excel:

1. Lee el **anexo tarifario** tal como lo manda el prestador (cualquier formato de Excel).
2. Detecta solo las columnas de **código, descripción y tarifa**. Si se equivoca, las cambias.
3. Busca cada código en tu **LIBRO GENERAL BUSCADOR CODIGOS**:
   - Traza 2021→2025 (hoja Trazabilidad_BD) y Traza del Ministerio 2014→2026.
   - Si el código **no está vigente**, le pone el **homólogo vigente** (Res. 2706 de 2025).
   - Si se **eliminó** o se **desagregó**, lo marca para revisar y muestra las opciones.
   - Clasifica el **TIPO**: CUPS, SUBCODIGOS, APOYO_LOGISTICO, CUMS, INSUMOS_DISPOSITIVOS, PAQUETE.
   - Si la descripción del prestador habla de algo específico (telemedicina, pediátrico, énfasis…), **sugiere el subcódigo**.
   - Si el anexo **no trae código**, lo busca por **descripción**.
4. Saca el **NIT, el nombre y los contratos** de la hoja SHEET (matriz de contratación).
5. Cruza con el **reporte HAM** ("servicios por contratos") para validar la tarifa: CUMPLE / NO CUMPLE / NO PARAMETRIZADO.
   - Toma solo los registros **Activos**, uno por contrato y código (aunque HAM lo repita por municipio).
   - Si el anexo trae un código que en HAM ya existe con **otro código y la misma tarifa** (por ejemplo, un paquete P890208-1), te ofrece usar el de HAM.
   - Hoja **ANEXO_VS_HAM**: lo que falta parametrizar, las tarifas distintas y los códigos que están en HAM pero no en el anexo (incluidos los **códigos no vigentes** que conviene inactivar).
6. **Glosas** (Paso 6): adjunta el reporte de glosas del cliente y la app te dice la **causa** de cada glosa y **a quién le toca corregirla**:
   | Causa | Responsable |
   |---|---|
   | Facturó varias sesiones en una sola unidad (ej. 381.600 = 12 × 31.800 con cantidad 1) | Prestador |
   | Cobró más de lo pactado | Prestador |
   | Código no contratado (no está en el anexo) | Prestador |
   | Radicó con código no vigente | Prestador |
   | Contratado en el anexo pero no parametrizado en HAM | **Parametrización** |
   | Tarifa en HAM distinta al anexo | **Parametrización** |
   | Tarifa correcta (la glosa no debería existir) | Cuentas médicas |

   Descargas el archivo **ANALISIS_GLOSAS_{NIT}.xlsx**, con un resumen, el detalle por código y el detalle por factura.
7. Genera el **17.ANEX_{NIT}_{NOMBRE}.xlsx**, con la hoja `Tecnologías_` igual a tu plantilla, más las hojas `ANALISIS` y `RESUMEN`.
8. Extras: consulta de CUMS en **INVIMA** (datos.gov.co), historial de acciones, vista de **Modificados** en pantalla completa (con descarga `.xlsx`/`.csv`) y un **agente IA** (**OpenRouter** o **NVIDIA NIM**) que decide los casos dudosos. Solo puede elegir códigos que existen en tu base, así no se inventa nada.

Probado con tus anexos: **ONCOFEM** salió idéntico a tu 17.ANEX (44/44 CUMPLE). En **UNIDAD SAN FELIPE** acertó 5 de 6 ítems, y el sexto lo dejó marcado para revisar.

---

## Instalación (una sola vez)

Necesitas **Python 3.10 o superior**.

```bash
cd parametrizador
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Mac/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

Copia tu `LIBRO_GENERAL_BUSCADOR_CODIGOS.xlsx` dentro de la carpeta `data/`.

(Opcional) Copia `.env.example` como `.env` y pon tu API key de **OpenRouter** (`OPENROUTER_API_KEY`) o **NVIDIA NIM** (`NVIDIA_API_KEY`). En servidores también puedes configurarlas mediante variables de entorno o `st.secrets`.

## Uso

```bash
streamlit run app.py
```

En Windows también puedes hacer doble clic en **iniciar.bat**. Se abre en el navegador (http://localhost:8501).

| Pestaña | Para qué sirve |
|---|---|
| **📚 Bases de búsqueda** | Cargar el libro completo, **alimentar una sola base** (servicios, subcódigos, CUMS, insumos, paquetes, apoyos, traza, matriz de contratos) con un export nuevo, y ver/editar **mis equivalencias** |
| **📄 Contratos y otrosí** | Pegas los contratos (como vengan) → los busca en la matriz de activos → te dice si **tienen otrosí**, de qué fue, si están vigentes y su estado |
| **⚙️ Parametrizar** | Paso 1 anexo → Paso 2 servicios por contrato HAM → Paso 3 prestador y contratos → Paso 4 procesar |
| **⚠️ Glosas** | Causa de cada glosa y a quién le toca |
| **🔎 Buscador** | Por código (cualquier año → vigente) o por descripción, y subcódigos de un código |
| **💊 INVIMA** / **🤖 Agente IA** | Consultas INVIMA en vivo y asistente IA (OpenRouter / NVIDIA NIM) |
| **🕘 Historial** | Bitácora local de anexos procesados y descargas TXT/CSV |
| **🩺 Diagnóstico** | Registro de errores/avisos, **reparación automática** de anexos y descarga de la traza para soporte |

**Qué hace al procesar** (exactamente tu ejercicio):
1. Busca el **código vigente** de cada ítem (si cambió, pone el homólogo; si no hay código, lo busca por descripción).
2. **Redondea** la tarifa.
3. **Cruza** con el servicio por contrato HAM, contrato por contrato:
   - ✅ **OK**: está en HAM con la misma tarifa.
   - ➕ **PARAMETRIZAR**: está en el anexo pero no en HAM.
   - ✏️ **ACTUALIZAR TARIFA**: está en los dos, pero la tarifa de HAM es distinta.
   - 🗑️ **ELIMINAR**: está en HAM pero no en el anexo (sobra). Avisa si además es un código no vigente.
   - 🔎 **REVISAR**: ítems sin código vigente claro.
4. Si el ítem ya existe en HAM con **otro código y la misma tarifa** (un subcódigo o paquete), usa el de HAM.
5. Genera el **17.ANEX_{NIT}_{NOMBRE}.xlsx** con las hojas: Tecnologías_, ANALISIS, RESUMEN, CRUCE_HAM, PARAMETRIZAR, ELIMINAR_DE_HAM, ACTUALIZAR_TARIFA, REVISAR y CONTRATOS.

Si corriges un código a mano, presiona **"Guardar mis correcciones como equivalencias"**: la próxima vez que llegue ese mismo código o descripción, la app lo aplica sola.

## Cómo actualizar las reglas

- Cada año, cuando salga la nueva resolución CUPS, actualiza tu libro (Trazabilidad_BD y los maestros "PEGAR …") y vuelve a construir la base.
- Los umbrales de parecido y la tolerancia de tarifa están en `config.py`.

## Estructura

```
app.py                  Interfaz web (incluye vista Modificados y modo pantalla completa)
config.py               Configuración (columnas del 17.ANEX, umbrales, recarga .env/secrets)
core/base.py            Lee el LIBRO GENERAL y crea la base rápida (data/base_cache)
core/homologar.py       Reglas de vigencia, homologación, subcódigos y búsqueda por descripción
core/anexo.py           Lee anexos por bloques y sanea encabezados/columnas
core/ham.py             Lee el reporte HAM y compara anexo vs HAM (incluye cruce por bloques)
core/glosas.py          Clasifica las glosas por causa y responsable
core/contratos.py       Busca contratos en la matriz y detecta otrosí
core/equivalencias.py   Recuerda tus correcciones (data/equivalencias.csv)
core/historial.py       Registra historial local de acciones (data/historial.jsonl)
core/diagnostico.py     Diagnóstico persistente y auto-reparación
core/motor.py           Cruce, modificados, armado del 17.ANEX y exportación a Excel
core/ia.py              Agente IA (OpenRouter con respaldo :free y NVIDIA NIM)
core/invima.py          Consulta CUM en datos abiertos del INVIMA
core/ui.py              Sistema visual minimalista, logo SVG y gráficos Altair
tests/                  Pruebas automatizadas con pytest
PROMPTS.md              Prompts para Claude Code y para el chat
```

## Procesamiento de alto volumen y diagnóstico

A partir de esta versión la app soporta hasta **5.000.000 de tecnologías** por anexo sin cargar todo en RAM:

- **Lectura por bloques** (`core/anexo.py`): `abrir_anexo`, `iterar_filas_crudas`, `iterar_tabla_cruda`, `inspeccionar` e `iterar_items`. Sanea encabezados (BOM, tildes, espacios), detecta la fila de encabezado y conserva el número de fila original (`FILA`) en cada bloque.
- **Modo alto volumen** a partir de `UMBRAL_VOLUMEN = 100_000` ítems (`config.py`): `procesar_volumen` persiste el análisis en parquet por bloques de `CHUNK_TECNOLOGIAS = 50_000` dentro de `data/volumen`, muestra una vista acotada (`MAX_FILAS_VISTA = 2_000`) y permite descargar el **17.ANEX completo** y los CSV de modificados/cruce HAM sin abrir el editor manual.
- **Exportación escalable** (`core/motor.py`): `exportar_excel` usa `openpyxl` en modo `write_only`, divide automáticamente las hojas `Tecnologías_` y `ANALISIS` cuando superan `LIMITE_FILAS_HOJA_EXCEL = 1_048_576` filas y aplica formatos/validaciones solo sobre las primeras `MAX_FILAS_ESTILO_EXCEL = 5_000` filas.
- **Cruce HAM por bloques** (`core/ham.py`): `iterar_comparacion_ham` y `resumir_comparativo_iter` evitan materializar la comparación completa en memoria.
- **Diagnóstico persistente** (`core/diagnostico.py`): registra errores y avisos en `data/diagnostico.jsonl` / `data/diagnostico.log` (sin secretos), ofrece **Reparar automáticamente** y permite descargar el informe desde la pestaña **🩺 Diagnóstico**.

No se agregaron dependencias de Python: se usan `pandas`, `pyarrow` y `openpyxl` ya incluidos en `requirements.txt`.

## Despliegue automático (AJMC Corporation / actualizador V2.0)

Cada actualización publicada en `main` debe ser compatible con el servidor de despliegue automático sin intervención manual:

- Servidor: Kali Linux, `/var/www/ajmc/parametrica`, `https://parametrica.ajmc.dev`, servicio `parametrica.service` (Streamlit en puerto interno `8502`, Apache/Cloudflare Tunnel en `18083`) y actualizador `parametrica-auto.service` cada 5 minutos, ejecutado por `parametrica-svc`.
- **No modificar** puertos, dominio, Apache, Cloudflare ni servicios systemd existentes.
- **No sobrescribir** `.env`, el libro maestro `data/LIBRO_GENERAL_BUSCADOR_CODIGOS.xlsx`, `data/base_cache/` ni los datos locales del servidor.
- Toda carpeta de escritura debe estar dentro de `data/` o `salidas/` y declararse en `deploy.json` en la raíz del repositorio, con la estructura exclusiva:

```json
{
    "directories": [
        "data/base_cache",
        "data/volumen",
        "data/reportes",
        "salidas",
        "salidas/exportaciones"
    ],
    "environment": {}
}
```

- Las claves de API se referencian **solo por el nombre del secreto** almacenado en `/etc/parametrica-auto/secrets.json` (o variables de entorno / `.env` local / `st.secrets`), **nunca** con valores literales en GitHub.
- Requisitos de instalación sin cambios: Python 3.10+ y `pip install -r requirements.txt`. `config.py` crea automáticamente `data/`, `data/base_cache`, `data/volumen` y `salidas/` al iniciar.
- **Migración e impacto de archivos retirados del control de versiones**:
  - Se retiraron del seguimiento de Git (`git rm --cached`, sin borrar copias locales en este equipo) los siguientes archivos sensibles o de caché local:
    - `.env` (credenciales reales locales).
    - `data/base_cache/apoyos.parquet`, `contratos.parquet`, `insumos.parquet`, `medicamentos.parquet`, `meta.json`, `paquetes.parquet`, `servicios.parquet`, `subcodigos.parquet`, `traza.parquet` y `traza_min.parquet` (caché local e información contractual privada).
  - **Efecto al sincronizar (`git pull`) en servidores existentes**: dado que esos archivos estaban versionados en commits anteriores de `main`, cuando el actualizador V2.0 o un `git pull` descargue esta actualización, Git eliminará `.env` y `data/base_cache/*` del árbol de trabajo del servidor si provenían del repositorio.
  - **Acción requerida en el servidor**:
    1. Respaldar previamente `.env` y `data/base_cache/` fuera de la carpeta del repositorio (o restaurarlos tras el `pull` con propietario `parametrica-svc`), o reconstruir la caché desde **📚 Bases de búsqueda** con `data/LIBRO_GENERAL_BUSCADOR_CODIGOS.xlsx`.
    2. Asegurar la existencia de los directorios declarados en `deploy.json` (`data/base_cache`, `data/volumen`, `data/reportes`, `salidas`, `salidas/exportaciones`).
    3. **Seguridad**: revocar y reemplazar en OpenRouter, NVIDIA NIM y OpenAI las claves API que quedaron expuestas en commits anteriores del historial.
    4. No se reescribió el historial de Git ni se ejecutó `force-push`, para mantener la sincronización lineal de `parametrica-auto.service`.

## Limitaciones conocidas

- **Reporte HAM**: ya reconoce el formato "servicios_por_contratos_ham" (NUMEROCONTRATO, CODIGO, VALORUNITARIO, ESTADO…). Si cambia, eliges las columnas a mano.
- **Anexos tipo matriz** (por ejemplo, ambulancias con valor día / noche / medicalizado en columnas distintas): hay que elegir la columna de tarifa o pasar el anexo a formato lista.
- **INVIMA**: necesita internet. Verifica en datos.gov.co el ID del conjunto "CUM vigentes" (está en `.env`).
- Los datos de pacientes **no** se envían a la IA. Solo se envían el código, la descripción y los candidatos.
