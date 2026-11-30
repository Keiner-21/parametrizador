"""Parametrizador de anexos tarifarios - app web (Streamlit).
Ejecutar:  streamlit run app.py
Flujo: Anexo -> códigos vigentes -> redondeo -> cruce con HAM -> PARAMETRIZAR / ELIMINAR / ACTUALIZAR -> 17.ANEX
"""
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

import config
from core import base as kb
from core import contratos as CT
from core import equivalencias as EQ
from core import glosas as G
from core import ia, invima
from core.anexo import leer_libro, elegir_hoja, detectar_encabezado, tabla_con_encabezado, sugerir_columnas, extraer_items
from core.ham import (leer_reporte_ham, sugerir_columnas_ham, tabla_ham, indice_ham, comparar_anexo_vs_ham,
                      aplicar_codigos_ham)
from core.homologar import resolver_codigo, revisar_subcodigo, buscar_por_descripcion
from core.motor import (analizar, reaplicar_codigos, armar_17anex, exportar_excel, resumen, nombre_salida,
                        buscar_prestador)
from core.utils import texto

st.set_page_config(page_title="Parametrizador de anexos", page_icon="🩺", layout="wide")
NINGUNA = "(ninguna)"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
ss = st.session_state

st.markdown("""
<style>
div[data-testid="stMetric"] {background:#F4F7FB;border:1px solid #DCE3EC;border-radius:10px;padding:10px 14px;}
.paso {background:#1F4E78;color:white;padding:6px 12px;border-radius:8px;font-weight:600;margin:14px 0 6px 0;}
</style>""", unsafe_allow_html=True)


def paso(txt):
    st.markdown(f'<div class="paso">{txt}</div>', unsafe_allow_html=True)


@st.cache_resource(show_spinner="Cargando bases de búsqueda…")
def cargar_base(_marca):
    return kb.Base()


# ================================ BARRA LATERAL ================================
with st.sidebar:
    st.title("🩺 Parametrizador")
    st.caption("Anexo → código vigente → redondeo → cruce HAM → 17.ANEX")
    usuario = st.text_input("Tu nombre (para el historial)", ss.get("usuario", ""))
    ss.usuario = usuario
    st.divider()
    provs = ia.proveedores_disponibles()
    proveedor = st.selectbox("🤖 IA", provs) if provs else None
    if not provs:
        st.caption("IA apagada. Pon ANTHROPIC_API_KEY u OPENAI_API_KEY en el archivo .env.")

hay_base = all(r == "SÍ" for r in kb.estado_bases().CARGADA)
B = cargar_base(kb.info_cache().get("creado")) if hay_base else None

tabs = st.tabs(["⚙️ Parametrizar", "📄 Contratos y otrosí", "📚 Bases de búsqueda", "⚠️ Glosas",
                "🔎 Buscador", "💊 INVIMA", "💬 Agente IA"])
t_param, t_contr, t_bases, t_glosas, t_busc, t_invima, t_chat = tabs

# ================================ BASES ================================
with t_bases:
    st.subheader("📚 Bases de búsqueda")
    st.caption("Son las tablas con las que se cruza cada código (o descripción). Puedes cargar el libro completo "
               "o actualizar una sola base cuando descargues un export nuevo de HAM.")
    st.dataframe(kb.estado_bases().drop(columns=["CLAVE"]), width="stretch", hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Opción A · Cargar el LIBRO GENERAL BUSCADOR CODIGOS completo**")
        libro = st.file_uploader("Libro completo (.xlsx)", type=["xlsx"], key="libro_up")
        ruta = st.text_input("…o ruta del libro en tu PC", str(config.LIBRO_DEFAULT))
        if st.button("🔄 Construir todas las bases", width="stretch"):
            destino = Path(ruta)
            if libro is not None:
                destino = config.DATA_DIR / "LIBRO_GENERAL_BUSCADOR_CODIGOS.xlsx"
                destino.write_bytes(libro.getbuffer())
            barra = st.progress(0.0)
            try:
                kb.construir_cache(destino, lambda p, m: barra.progress(p, text=m))
                st.cache_resource.clear()
                st.success("Bases listas ✅")
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(f"No se pudo: {e}")
    with c2:
        st.markdown("**Opción B · Alimentar UNA base**")
        comp = st.selectbox("¿Qué base vas a actualizar?", list(kb.COMPONENTES),
                            format_func=lambda k: kb.COMPONENTES[k]["nombre"])
        arch_comp = st.file_uploader("Archivo (mismo formato que la hoja del libro / export de HAM)",
                                     type=["xlsx", "csv"], key="comp_up")
        if arch_comp is not None and st.button("⬆️ Reemplazar esta base", width="stretch"):
            try:
                n = kb.actualizar_componente(comp, arch_comp)
                st.cache_resource.clear()
                st.success(f"Base actualizada con {n:,} filas ✅".replace(",", "."))
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(str(e))

    st.divider()
    st.markdown("**Opción C · Mis equivalencias** (lo que la app aprendió de tus correcciones)")
    st.caption("Si un prestador siempre manda '890208NSP', aquí queda que para ti es '890208-10'. "
               "La próxima vez se aplica sola. NIT vacío = aplica a todos los prestadores.")
    eq = EQ.cargar()
    eq_ed = st.data_editor(eq, num_rows="dynamic", width="stretch", hide_index=True, key="eq_editor")
    c1, c2 = st.columns(2)
    if c1.button("💾 Guardar equivalencias", width="stretch"):
        EQ.guardar(eq_ed.fillna(""))
        st.success("Guardadas.")
    up_eq = c2.file_uploader("Importar equivalencias (CSV/Excel con las mismas columnas)", type=["csv", "xlsx"])
    if up_eq is not None and st.button("Importar"):
        nuevo = pd.read_csv(up_eq, dtype=str) if up_eq.name.endswith(".csv") else pd.read_excel(up_eq, dtype=str)
        EQ.guardar(pd.concat([eq, nuevo.reindex(columns=EQ.COLS)], ignore_index=True).fillna("").drop_duplicates())
        st.success("Importadas.")
        st.rerun()

if B is None:
    with t_param:
        st.warning("Primero carga las bases en la pestaña **📚 Bases de búsqueda**.")
    st.stop()

# ================================ CONTRATOS ================================
with t_contr:
    st.subheader("📄 Contratos y otrosí")
    st.caption("Pega los números de contrato (como vengan: uno por línea, separados por coma o 'CONTRATO No. ...'). "
               "Los busco en la matriz de contratos activos.")
    txt = st.text_area("Contratos", ss.get("txt_contratos", ""), height=110,
                       placeholder="20001S50060873-24\n20001C50060874-24")
    c1, c2 = st.columns([1, 1])
    nit_busq = c2.text_input("…o busca todos los contratos de un NIT / nombre", "")
    if c1.button("🔍 Consultar en la matriz", type="primary", width="stretch"):
        lista = CT.extraer_contratos(txt)
        if nit_busq:
            P = buscar_prestador(B, nit_busq)
            lista += [c for c in P["NUMERO_CONTRATO"].drop_duplicates() if c not in lista]
        ss.txt_contratos = txt
        ss.CI = CT.consultar(B, lista) if lista else pd.DataFrame()
    CI = ss.get("CI")
    if CI is not None and len(CI):
        enc = CI[CI.ENCONTRADO == "SÍ"]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Contratos consultados", len(CI))
        m2.metric("Encontrados", len(enc))
        m3.metric("Con otrosí", int((enc.get("TIENE_OTROSI", pd.Series(dtype=str)) == "SÍ").sum()))
        m4.metric("Vencidos", int((enc.get("VIGENTE_HOY", pd.Series(dtype=str)) == "NO").sum()))
        for r in enc.itertuples():
            if r.TIENE_OTROSI == "SÍ":
                st.warning(f"**{r.CONTRATO}** ({r.RAZON_SOCIAL}) — {r.OBSERVACION}")
        for r in CI[CI.ENCONTRADO == "NO"].itertuples():
            st.error(f"**{r.CONTRATO}**: no está en la matriz de contratos activos.")
        st.dataframe(CI, width="stretch", hide_index=True)
        if len(enc) and st.button("✅ Usar estos contratos en la parametrización", width="stretch"):
            ss.contratos_sel = enc.CONTRATO.tolist()
            ss.nit_sel, ss.nombre_sel = enc.NIT.iloc[0], enc.RAZON_SOCIAL.iloc[0]
            st.success("Listo. Ve a la pestaña ⚙️ Parametrizar.")

# ================================ PARAMETRIZAR ================================
class _Salir(Exception):
    """Termina la pestaña Parametrizar sin detener las demás."""


with t_param:
    try:
        st.subheader("⚙️ Parametrizar anexo tarifario")

        # ---------- Paso 1: anexo ----------
        paso("Paso 1 · Anexo tarifario del prestador")
        arch = st.file_uploader("Adjunta el anexo tal como lo envió el prestador", type=["xlsx", "xls", "xlsm", "csv"],
                                key="anexo")
        if arch is None:
            st.info("Adjunta un anexo para empezar. Opcional: carga los contratos en la pestaña 📄 Contratos.")
            raise _Salir()
        if ss.get("anexo_nombre") != arch.name:
            ss.update(anexo_nombre=arch.name, hojas=leer_libro(arch), A=None, CMP=None, IA={})
        hojas = ss.hojas
        nombres = list(hojas)
        c1, c2 = st.columns([2, 1])
        hoja = c1.selectbox("Hoja con las tarifas", nombres, index=nombres.index(elegir_hoja(hojas)))
        df_raw = hojas[hoja]
        fila_enc = c2.number_input("Fila de encabezados (0 = primera)", 0, max(len(df_raw) - 1, 0),
                                   detectar_encabezado(df_raw))
        T = tabla_con_encabezado(df_raw, int(fila_enc))
        sug = sugerir_columnas(T, B)
        op = [NINGUNA] + list(T.columns)
        c1, c2, c3 = st.columns(3)
        col_cod = c1.selectbox("Columna CÓDIGO", op, op.index(sug["codigo"]) if sug["codigo"] in op else 0)
        col_des = c2.selectbox("Columna DESCRIPCIÓN", op, op.index(sug["descripcion"]) if sug["descripcion"] in op else 0)
        col_tar = c3.selectbox("Columna TARIFA", op, op.index(sug["tarifa"]) if sug["tarifa"] in op else 0)
        items = extraer_items(T, None if col_cod == NINGUNA else col_cod, None if col_des == NINGUNA else col_des,
                              None if col_tar == NINGUNA else col_tar)
        with st.expander(f"Ver lo leído del anexo ({len(items)} ítems)"):
            st.dataframe(items, width="stretch", hide_index=True)

        # ---------- Paso 2: servicio por contrato HAM ----------
        paso("Paso 2 · Servicios por contrato HAM (lo que ya está parametrizado)")
        ham = st.file_uploader("Adjunta el reporte 'servicios_por_contratos_ham'", type=["xlsx", "xls", "csv"], key="ham")
        HT, hs = None, None
        if ham is not None:
            if ss.get("ham_nombre") != ham.name:
                ss.ham_nombre, ss.HT = ham.name, leer_reporte_ham(ham)[1]
                ss.A = None
            HT = ss.HT
            hs = sugerir_columnas_ham(HT)
            with st.expander("Columnas del reporte HAM (detectadas solas)"):
                oh = [NINGUNA] + list(HT.columns)
                cols = st.columns(5)
                for i, k in enumerate(["codigo", "tarifa", "contrato", "nit", "estado"]):
                    v = cols[i].selectbox(k.upper(), oh, oh.index(hs[k]) if hs.get(k) in oh else 0, key=f"hc_{k}")
                    hs[k] = None if v == NINGUNA else v

        # ---------- Paso 3: prestador y contratos ----------
        paso("Paso 3 · Prestador y contratos")
        contratos_ham = []
        if HT is not None and hs.get("contrato"):
            contratos_ham = sorted({CT.extraer_contratos(texto(x))[0] if CT.extraer_contratos(texto(x)) else texto(x).upper()
                                    for x in HT[hs["contrato"]]})
        pre = ss.get("contratos_sel") or CT.extraer_contratos(arch.name) or contratos_ham
        nit_def, nom_def = ss.get("nit_sel", ""), ss.get("nombre_sel", "")
        if not nit_def:
            info = CT.consultar(B, pre) if pre else pd.DataFrame()
            if len(info) and (info.ENCONTRADO == "SÍ").any():
                e = info[info.ENCONTRADO == "SÍ"].iloc[0]
                nit_def, nom_def = e.NIT, e.RAZON_SOCIAL
            else:
                P = buscar_prestador(B, Path(arch.name).stem)
                if len(P):
                    nit_def, nom_def = P.NIT.iloc[0], P.RAZON_SOCIAL.iloc[0]
                    pre = pre or CT.contratos_del_nit(B, nit_def)
        c1, c2 = st.columns([1, 2])
        nit = c1.text_input("NIT", nit_def)
        nombre = c2.text_input("Nombre del prestador", nom_def)
        opciones = sorted(set(pre) | set(CT.contratos_del_nit(B, nit) if nit else []) | set(contratos_ham))
        contratos = st.multiselect("Contratos a los que aplica el anexo", opciones, default=[c for c in pre if c in opciones])
        CI_sel = CT.consultar(B, contratos) if contratos else pd.DataFrame()
        if len(CI_sel):
            for r in CI_sel.itertuples():
                if r.ENCONTRADO == "NO":
                    st.error(f"{r.CONTRATO}: no está en la matriz de contratos activos.")
                elif r.TIENE_OTROSI == "SÍ":
                    st.warning(f"**{r.CONTRATO}** tiene otrosí — {r.OBSERVACION}")
                else:
                    st.caption(f"✔️ {r.CONTRATO} · {r.REGIMEN} · {r.MODALIDAD} · vigente hoy: {r.VIGENTE_HOY} · sin otrosí")
        c1, c2, c3 = st.columns(3)
        cont_otrosi = c1.selectbox("CONT_OTROSI", config.LISTA_CONT_OTROSI,
                                   index=1 if "TIENE_OTROSI" in CI_sel.columns and (CI_sel["TIENE_OTROSI"] == "SÍ").any() else 0)
        referente = c2.selectbox("REFERENTE_TARIFA", config.LISTA_REFERENTES, index=config.LISTA_REFERENTES.index("PROPIAS"))
        auto_ham = c3.toggle("Usar códigos que ya existen en HAM con la misma tarifa", value=True)

        # ---------- Paso 4: procesar ----------
        paso("Paso 4 · Transformar y cruzar")
        if st.button("▶️ Procesar: códigos vigentes → redondeo → cruce con HAM", type="primary", width="stretch"):
            with st.spinner("Buscando códigos vigentes, subcódigos y cruzando con HAM…"):
                A = analizar(B, items, EQ.indice(nit))
                TH = tabla_ham(HT, hs, nit) if HT is not None and hs.get("codigo") and hs.get("tarifa") else None
                CMP = None
                if TH is not None and contratos:
                    CMP = comparar_anexo_vs_ham(A, TH, contratos, B)
                    if auto_ham and (CMP.ACCION == "USAR CÓDIGO HAM").any():
                        A = reaplicar_codigos(B, aplicar_codigos_ham(A, CMP, TH))
                        CMP = comparar_anexo_vs_ham(A, TH, contratos, B)
                ss.update(A=A, TH=TH, CMP=CMP, A_original=A.copy(), IA={})

        A = ss.get("A")
        if A is None:
            raise _Salir()
        TH, CMP = ss.get("TH"), ss.get("CMP")

        # ---------- Resultados ----------
        paso("Resultado")
        cnt = CMP.ACCION.value_counts() if CMP is not None else pd.Series(dtype=int)
        m = st.columns(7)
        m[0].metric("Ítems", len(A))
        m[1].metric("Cambiaron código", int((A.CAMBIO_CODIGO == "SI").sum()))
        m[2].metric("✅ OK", int(cnt.get("OK", 0)))
        m[3].metric("➕ Parametrizar", int(cnt.get("PARAMETRIZAR", 0)))
        m[4].metric("✏️ Tarifa", int(cnt.get("ACTUALIZAR TARIFA", 0)))
        m[5].metric("🗑️ Eliminar", int(cnt.get("ELIMINAR", 0)))
        m[6].metric("🔎 Revisar", int((A.REVISAR == "SI").sum()))
        if CMP is None:
            st.info("Sin reporte HAM: solo se transformó el anexo (códigos vigentes y redondeo). "
                    "Adjunta el servicio por contrato HAM para saber qué parametrizar o eliminar.")

        r1, r2, r3, r4, r5, r6 = st.tabs(["📝 Anexo transformado", "➕ Parametrizar", "✏️ Actualizar tarifa",
                                          "🗑️ Eliminar de HAM", "🔎 Revisar", "📦 17.ANEX"])
        with r1:
            st.caption("Corrige **CODIGO_FINAL** si hace falta y presiona *Recalcular*. Lo amarillo es para revisar.")
            solo = st.toggle("Ver solo lo que hay que revisar", value=False)
            vista = A[A.REVISAR == "SI"] if solo else A
            ed = st.data_editor(vista, width="stretch", hide_index=True, key="editor",
                                disabled=[c for c in A.columns if c != "CODIGO_FINAL"],
                                column_config={"ALTERNATIVAS": st.column_config.TextColumn(width="large"),
                                               "OBSERVACION": st.column_config.TextColumn(width="large")})
            A.loc[ed.index, "CODIGO_FINAL"] = ed["CODIGO_FINAL"]
            c1, c2, c3 = st.columns(3)
            if c1.button("🔁 Recalcular con mis correcciones", width="stretch"):
                A = reaplicar_codigos(B, A)
                ss.A = A
                if TH is not None and contratos:
                    ss.CMP = comparar_anexo_vs_ham(A, TH, contratos, B)
                st.rerun()
            if c2.button("🧠 Guardar mis correcciones como equivalencias", width="stretch"):
                orig = ss.get("A_original")
                cambios = [(r.CODIGO_ANEXO, r.DESCRIPCION_ANEXO, r.CODIGO_FINAL) for i, r in A.iterrows()
                           if orig is not None and texto(r.CODIGO_FINAL) and texto(r.CODIGO_FINAL) != texto(orig.at[i, "CODIGO_FINAL"])]
                n = EQ.agregar(cambios, nit, ss.get("usuario", ""))
                st.success(f"{n} equivalencias nuevas guardadas ({len(cambios)} correcciones).")
            if proveedor and c3.button(f"🤖 Que {proveedor} decida los dudosos", width="stretch"):
                rev = A[A.REVISAR == "SI"]
                barra = st.progress(0.0)
                for n_, (i, r) in enumerate(rev.iterrows(), 1):
                    res = revisar_subcodigo(B, resolver_codigo(B, r.CODIGO_ANEXO, r.DESCRIPCION_ANEXO), r.DESCRIPCION_ANEXO)
                    cands = list(res.get("alternativas", []))
                    if res.get("codigo_vigente"):
                        cands.insert(0, (res["codigo_vigente"], res["descripcion_ham"], res["tipo"], 0))
                    cands += [x for x in buscar_por_descripcion(B, r.DESCRIPCION_ANEXO, 8) if x[0] not in {y[0] for y in cands}]
                    try:
                        ss.IA[i] = ia.decidir_codigo(proveedor, r.CODIGO_ANEXO, r.DESCRIPCION_ANEXO, cands[:15])
                    except Exception as e:  # noqa: BLE001
                        ss.IA[i] = {"codigo": "", "confianza": 0, "razon": f"Error IA: {e}"}
                    barra.progress(n_ / max(len(rev), 1))
            if ss.get("IA"):
                st.dataframe(pd.DataFrame([{"FILA": A.at[i, "FILA"], "DESCRIPCION": A.at[i, "DESCRIPCION_ANEXO"],
                                            "ACTUAL": A.at[i, "CODIGO_FINAL"], "IA": v["codigo"],
                                            "CONFIANZA": v["confianza"], "RAZON": v["razon"]} for i, v in ss.IA.items()]),
                             width="stretch", hide_index=True)
                if st.button("✅ Aplicar sugerencias IA (confianza ≥ 70)"):
                    for i, v in ss.IA.items():
                        if v["codigo"] and (v.get("confianza") or 0) >= 70:
                            A.at[i, "CODIGO_FINAL"] = v["codigo"]
                            A.at[i, "OBSERVACION"] = f"{A.at[i, 'OBSERVACION']} | IA: {v['razon']}"
                    ss.A = reaplicar_codigos(B, A)
                    if TH is not None and contratos:
                        ss.CMP = comparar_anexo_vs_ham(ss.A, TH, contratos, B)
                    st.rerun()

        def _lista(accion, vacio):
            if CMP is None:
                st.info("Adjunta el reporte HAM para ver esta lista.")
                return
            sub = CMP[CMP.ACCION == accion].drop(columns=["FILA_ANALISIS"])
            if sub.empty:
                st.success(vacio)
            else:
                st.dataframe(sub, width="stretch", hide_index=True)

        with r2:
            st.caption("Están en el anexo con código vigente pero **no están en HAM** para ese contrato.")
            _lista("PARAMETRIZAR", "Nada por parametrizar 🎉")
        with r3:
            st.caption("Están en HAM pero con una **tarifa distinta** a la del anexo (ya redondeada).")
            _lista("ACTUALIZAR TARIFA", "Todas las tarifas de HAM coinciden con el anexo.")
        with r4:
            st.caption("Están en HAM pero **no están en el anexo**: sobran y se deben eliminar/inactivar.")
            _lista("ELIMINAR", "En HAM no sobra nada.")
        with r5:
            st.caption("Ítems del anexo sin código vigente claro (eliminados, desagregados, sin código).")
            _lista("REVISAR", "Nada pendiente por revisar en el cruce.")
            st.dataframe(A[A.REVISAR == "SI"][["FILA", "CODIGO_ANEXO", "DESCRIPCION_ANEXO", "CODIGO_FINAL", "ESTADO_CODIGO",
                                               "OBSERVACION", "ALTERNATIVAS"]], width="stretch", hide_index=True)
        with r6:
            if not contratos or not nit:
                st.warning("Faltan el NIT o los contratos (Paso 3).")
            else:
                A2 = reaplicar_codigos(B, A)
                idx_ham = indice_ham(TH) if TH is not None else None
                TEC = armar_17anex(A2, nit, nombre, contratos, cont_otrosi, referente, idx_ham)
                CMP2 = comparar_anexo_vs_ham(A2, TH, contratos, B) if TH is not None else None
                R = resumen(A2, TEC, nit, nombre, contratos, CMP2)
                st.dataframe(TEC, width="stretch", hide_index=True)
                datos = exportar_excel(TEC, A2, R, CMP2, CI_sel)
                nom = nombre_salida(nit, nombre)
                (config.SALIDAS_DIR / nom).write_bytes(datos)
                st.download_button(f"⬇️ Descargar {nom}", datos, file_name=nom, mime=XLSX, type="primary", width="stretch")
                st.caption("Incluye las hojas: Tecnologías_, ANALISIS, RESUMEN, CRUCE_HAM, PARAMETRIZAR, ELIMINAR_DE_HAM, "
                           f"ACTUALIZAR_TARIFA, REVISAR y CONTRATOS. Copia guardada en {config.SALIDAS_DIR}")
                ss.contexto_ia = (f"Prestador {nit} {nombre}. Contratos {contratos}.\nResumen: {R}\n"
                                  f"Cruce HAM:\n{CMP2.to_csv(index=False) if CMP2 is not None else 'sin HAM'}")[:15000]
    except _Salir:
        pass

# ================================ GLOSAS ================================
with t_glosas:
    st.subheader("⚠️ Glosas del cliente")
    st.caption("Cruza el reporte de glosas con el anexo procesado y con HAM: causa de cada glosa y a quién le toca.")
    gl = st.file_uploader("Reporte de glosas", type=["xlsx", "xls", "csv"], key="glosas")
    if gl is not None:
        if ss.get("gl_nombre") != gl.name:
            ss.gl_nombre, ss.GL = gl.name, G.leer_glosas(gl)
        if ss.get("A") is None:
            st.info("Tip: procesa primero el anexo en ⚙️ Parametrizar para comparar contra las tarifas pactadas.")
        TH_ = ss.get("TH")
        D = G.clasificar(B, ss.GL, ss.get("A"), indice_ham(TH_) if TH_ is not None else None)
        PC, PCOD = G.resumir(D)
        m1, m2, m3 = st.columns(3)
        m1.metric("Glosas", f"{len(D):,}".replace(",", "."))
        m2.metric("Valor glosado", f"$ {D.VALOR_GLOSA.sum():,.0f}".replace(",", "."))
        m3.metric("Le tocan a parametrización", int((D.RESPONSABLE == "PARAMETRIZACIÓN").sum()))
        st.dataframe(PC, width="stretch", hide_index=True)
        st.dataframe(PCOD, width="stretch", hide_index=True)
        nit_g = ss.get("nit_sel") or (D.CONTRATO.iloc[0][:5] if len(D) else "")
        datos_g = G.exportar(D, PC, PCOD, {"Archivo": gl.name, "Glosas": len(D), "Valor glosado": D.VALOR_GLOSA.sum(),
                                           "Fecha": datetime.now().strftime("%Y-%m-%d %H:%M")})
        st.download_button("⬇️ Descargar análisis de glosas", datos_g, file_name=f"ANALISIS_GLOSAS_{Path(gl.name).stem}.xlsx",
                           mime=XLSX, width="stretch")
        ss.contexto_ia = ss.get("contexto_ia", "") + f"\nGlosas por causa:\n{PC.to_csv(index=False)}"

# ================================ BUSCADOR ================================
with t_busc:
    st.subheader("🔎 Buscar por código o por descripción")
    c1, c2 = st.columns(2)
    with c1:
        cods = st.text_area("Códigos de cualquier año (uno por línea)", "937300\n908416\nA10001\n890208NSP", height=150)
        if st.button("Buscar códigos", width="stretch"):
            filas = []
            for c in [x for x in cods.splitlines() if x.strip()]:
                r = resolver_codigo(B, c)
                filas.append({"CODIGO": c.strip(), "VIGENTE": r["codigo_vigente"], "TIPO": r["tipo"],
                              "DESCRIPCION": r["descripcion_ham"], "ESTADO": r["estado_codigo"], "DETALLE": r["detalle"],
                              "SUBCODIGOS": len(B.subs_por_base.get(r["codigo_vigente"], []))})
            ss.res_cod = pd.DataFrame(filas)
    with c2:
        q = st.text_input("Descripción", "TERAPIA OCUPACIONAL ENFASIS EN CONDUCTA")
        tipos = st.multiselect("Buscar en", ["CUPS", "SUBCODIGOS", "APOYO_LOGISTICO", "PAQUETE"],
                               ["CUPS", "SUBCODIGOS", "APOYO_LOGISTICO", "PAQUETE"])
        if q:
            ss.res_desc = pd.DataFrame(buscar_por_descripcion(B, q, 15, tipos),
                                       columns=["CODIGO", "DESCRIPCION", "TIPO", "PARECIDO_%"])
    if ss.get("res_cod") is not None:
        st.dataframe(ss.res_cod, width="stretch", hide_index=True)
    if ss.get("res_desc") is not None:
        st.dataframe(ss.res_desc, width="stretch", hide_index=True)
    sc = st.text_input("Ver subcódigos de un código (ej. 938303)")
    if sc:
        subs = B.subs_por_base.get(sc.strip().upper(), [])
        st.dataframe(pd.DataFrame([{"SUBCODIGO": s, **B.subcodigos[s]} for s in subs]), width="stretch", hide_index=True)

# ================================ INVIMA ================================
with t_invima:
    st.subheader("💊 Consulta INVIMA (CUM vigentes · datos.gov.co)")
    c1, c2 = st.columns(2)
    cum = c1.text_input("CUM (expediente-consecutivo)", placeholder="19933064-6")
    nom_med = c2.text_input("…o nombre / principio activo", placeholder="ACETAMINOFEN")
    if st.button("Consultar INVIMA"):
        try:
            filas = invima.consultar_cum(cum) if cum else invima.buscar_texto(nom_med)
            err = [f for f in filas if "_error" in f]
            ok = [f for f in filas if "_error" not in f]
            if err:
                st.error(f"Error consultando INVIMA: {err[0]['_error']}")
            if ok:
                st.dataframe(pd.DataFrame(ok), width="stretch")
            elif not err:
                st.info("Sin resultados en CUM vigentes.")
        except Exception as e:  # noqa: BLE001
            st.error(f"No se pudo consultar: {e}")
    if cum and B.medicamentos.get(cum.strip().upper()):
        st.write("En tu maestro de medicamentos HAM:", B.medicamentos[cum.strip().upper()])

# ================================ CHAT IA ================================
with t_chat:
    st.subheader("💬 Agente de parametrización")
    if not proveedor:
        st.info("Configura una API key (Claude u OpenAI) en el archivo .env para usar el agente.")
    else:
        hist = ss.setdefault("chat", [])
        for msg in hist:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
        pregunta = st.chat_input("Pregunta sobre el anexo, el cruce o un código…")
        if pregunta:
            hist.append({"role": "user", "content": pregunta})
            with st.chat_message("user"):
                st.markdown(pregunta)
            with st.chat_message("assistant"):
                try:
                    resp = ia.chatear(proveedor, hist, ss.get("contexto_ia", ""))
                except Exception as e:  # noqa: BLE001
                    resp = f"Error con la IA: {e}"
                st.markdown(resp)
            hist.append({"role": "assistant", "content": resp})
