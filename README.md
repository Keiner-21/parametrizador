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
8. Extras: consulta de CUMS en **INVIMA** (datos.gov.co) y un **agente IA** (Claude o ChatGPT) que decide los casos dudosos. Solo puede elegir códigos que existen en tu base, así no se inventa nada.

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

(Opcional) Copia `.env.example` como `.env` y pon tu API key de Claude u OpenAI.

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
| **💊 INVIMA** / **💬 Agente IA** | Consultas y ayuda |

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
app.py              Interfaz web
config.py           Configuración (columnas del 17.ANEX, umbrales, claves)
core/base.py        Lee el LIBRO GENERAL y crea la base rápida (data/base_cache)
core/homologar.py   Reglas de vigencia, homologación, subcódigos y búsqueda por descripción
core/anexo.py       Lee anexos de cualquier formato y detecta columnas
core/ham.py         Lee el reporte HAM y compara anexo vs HAM
core/glosas.py      Clasifica las glosas por causa y responsable
core/contratos.py   Busca contratos en la matriz y detecta otrosí
core/equivalencias.py  Recuerda tus correcciones (data/equivalencias.csv)
core/motor.py       Cruce, armado del 17.ANEX y exportación a Excel
core/ia.py          Agente Claude / ChatGPT
core/invima.py      Consulta CUM en datos abiertos del INVIMA
PROMPTS.md          Prompts para Claude Code y para el chat
```

## Limitaciones conocidas

- **Reporte HAM**: ya reconoce el formato "servicios_por_contratos_ham" (NUMEROCONTRATO, CODIGO, VALORUNITARIO, ESTADO…). Si cambia, eliges las columnas a mano.
- **Anexos tipo matriz** (por ejemplo, ambulancias con valor día / noche / medicalizado en columnas distintas): hay que elegir la columna de tarifa o pasar el anexo a formato lista.
- **INVIMA**: necesita internet. Verifica en datos.gov.co el ID del conjunto "CUM vigentes" (está en `.env`).
- Los datos de pacientes **no** se envían a la IA. Solo se envían el código, la descripción y los candidatos.
