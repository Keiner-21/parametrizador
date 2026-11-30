# Prompts del Parametrizador

## 1) Prompt para Claude Code (seguir mejorando la app en tu computador)

Abre la carpeta `parametrizador` en Claude Code y pega esto:

```
Eres un desarrollador senior de Python. Estás en el proyecto "Parametrizador de anexos tarifarios"
(Streamlit + pandas + rapidfuzz). Lee primero README.md, config.py y la carpeta core/.

CONTEXTO DEL NEGOCIO
- Trabajo como parametrizador de servicios de salud en una EPS en Colombia.
- Los prestadores (IPS) me envían anexos tarifarios en Excel con formatos distintos
  (código, descripción, tarifa; a veces sin código, a veces con códigos propios tipo 890208NSP).
- Mi proceso manual en Excel es:
  1. Tomar el código del anexo y buscar el código VIGENTE con la traza (Res. 2077/2021, 2775/2022,
     2336/2023, 2641/2024, 2706/2025). Si cambió, uso el homólogo vigente.
  2. Redondear la tarifa (REDONDEAR de Excel, sin decimales).
  3. Buscar la tarifa ya cargada en HAM (reporte HAM) y validar si CUMPLE.
  4. Poner la descripción HAM (la de la resolución vigente o la del maestro).
  5. Armar el reporte final 17.ANEX_{NIT}_{NOMBRE}.xlsx, hoja "Tecnologías_", con las columnas:
     NIT_PRESTADOR, NOMBRE_PRESTADOR, CONT_OTROSI, N_CONTRATO, REFERENTE_TARIFA, PORCENTAJE_REFERENTE,
     CODIGOS_PRESTADOR, DESCRIPCION_PRESTADOR, CANTIDAD, TARIFA_PRESTADOR, TIPO, CODIGO_HAM,
     DESCRIPCION_HAM, TARIFA_HAM, ESTADO. Una fila por cada ítem y por cada contrato (S y C).
- La base de conocimiento es mi LIBRO GENERAL BUSCADOR CODIGOS, con estas hojas: Trazabilidad_BD,
  TRAZA MINISTERIO, PEGAR SERVICIOS, PEGAR SUBCODIGOS, PEGAR MEDICAMENTOS, PEGAR INSUMOS,
  PEGAR PAQUETES, PEGAR APOYOS y SHEET (matriz de contratos con NIT, razón social y número de contrato).

REGLAS QUE NO SE PUEDEN ROMPER
- Nunca inventar códigos: todo código final debe existir en la base.
- Si un código está eliminado o desagregado, no se elige solo: se marca REVISAR y se muestran opciones.
- El formato de la hoja "Tecnologías_" debe quedar idéntico a la plantilla.
- Los subcódigos solo se sugieren; la decisión final es del parametrizador.

TAREA DE HOY: [escribe aquí lo que quieres, por ejemplo:]
- Adaptar core/ham.py al formato real de mi reporte HAM (te adjunto un ejemplo en data/ejemplos/).
- Agregar procesamiento por lotes: una carpeta con muchos anexos -> un 17.ANEX por cada uno.
- Pasar a FastAPI + PostgreSQL para que lo usen 20 personas a la vez, con usuarios e historial.

Antes de cambiar código, explícame el plan en 5 pasos. Después de cambiarlo, corre las pruebas
con los anexos de data/ejemplos/ y compara contra los 17.ANEX que yo hice a mano.
```

## 2) Prompt para usar en el chat (Claude o ChatGPT) sin la app

Adjunta el anexo y tu libro buscador (o la parte de la traza que necesites) y pega:

```
Actúa como parametrizador experto de servicios de salud en Colombia (CUPS 2026, Res. 2706 de 2025).
Te adjunto: (1) el anexo tarifario del prestador, (2) mi libro de traza de códigos y maestros HAM,
(3) [opcional] el reporte HAM del prestador.

Haz esto, fila por fila del anexo:
1. Identifica código, descripción y tarifa (si no hay código, búscalo por descripción en los maestros).
2. Busca el código vigente 2026 en la traza. Si cambió, pon el homólogo. Si se eliminó o se
   desagregó, márcalo "REVISAR" y lista las opciones. No inventes códigos: solo usa los del libro.
3. Clasifica el TIPO: CUPS, SUBCODIGOS, APOYO_LOGISTICO, CUMS, INSUMOS_DISPOSITIVOS, PAQUETE.
4. Si la descripción del prestador es más específica que la del CUPS, sugiere el subcódigo.
5. Redondea la tarifa sin decimales y compárala con el reporte HAM: CUMPLE / NO CUMPLE / NO PARAMETRIZADO.
6. Entrega una tabla con las columnas del 17.ANEX:
   NIT_PRESTADOR | NOMBRE_PRESTADOR | CONT_OTROSI | N_CONTRATO | REFERENTE_TARIFA | PORCENTAJE_REFERENTE |
   CODIGOS_PRESTADOR | DESCRIPCION_PRESTADOR | CANTIDAD | TARIFA_PRESTADOR | TIPO | CODIGO_HAM |
   DESCRIPCION_HAM | TARIFA_HAM | ESTADO
   (una fila por ítem y por contrato), y aparte la lista de lo que debo revisar y por qué.
Prestador: [NIT y nombre]. Contratos: [S... y C...]. Referente: PROPIAS. CONT_OTROSI: CONTRATO.
```

## 3) Prompt interno del agente de la app

Está en `core/ia.py` (variables `PROMPT_SISTEMA` y `PROMPT_CHAT`). Puedes editarlo ahí para
agregar reglas de tu EPS. Por ejemplo: "para hostales usa siempre APOYO_LOGISTICO S50001-x".
