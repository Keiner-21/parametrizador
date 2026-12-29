"""Parametrizador de anexos tarifarios - app web (Streamlit).
Ejecutar:  streamlit run app.py
Flujo: Anexo -> códigos vigentes -> redondeo -> cruce con HAM -> PARAMETRIZAR / ELIMINAR / ACTUALIZAR -> 17.ANEX
"""
from datetime import datetime
from io import BytesIO
from pathlib import Path

import pandas as pd
import streamlit as st

import config
from core import anexo as AX
from core import base as kb
from core import contratos as CT
from core import diagnostico as D
from core import equivalencias as EQ
from core import glosas as G
from core import historial as H
from core import ia, invima, ui
from core.anexo import extraer_items
from core.ham import (leer_reporte_ham, sugerir_columnas_ham, tabla_ham, indice_ham, comparar_anexo_vs_ham,
                      aplicar_codigos_ham, iterar_comparacion_ham)
from core.homologar import resolver_codigo, revisar_subcodigo, buscar_por_descripcion
from core.motor import (analizar, reaplicar_codigos, armar_17anex, exportar_excel, exportar_excel_bloques,
                        resumen, nombre_salida, buscar_prestador, extraer_modificados, exportar_modificados_excel,
                        procesar_volumen, iterar_analisis_volumen, resumen_volumen, armar_17anex_bloques,
                        resumir_comparativo_iter, iterar_csv_bloques)
from core.utils import texto, limpiar_nit

_LOGO_PATH = Path(__file__).resolve().parent / "assets" / "logo.svg"
ss = st.session_state
_en_fs = bool(ss.get("fullscreen_vista"))
st.set_page_config(
    page_title="Parametrizador · EPS",
    page_icon=str(_LOGO_PATH) if _LOGO_PATH.exists() else "🩺",
    layout="wide",
    initial_sidebar_state="collapsed" if _en_fs else "expanded",
)
NINGUNA = "(ninguna)"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

ui.inyectar_estilos(fullscreen=_en_fs)
paso = ui.paso


@st.cache_resource(show_spinner="Cargando bases de búsqueda…")
def cargar_base(_marca):
    return kb.Base()


# ================================ BARRA LATERAL ================================
with st.sidebar:
    ui.render_sidebar_brand()
    st.divider()

    usuario = st.text_input("Responsable (historial)", ss.get("usuario", ""),
                             placeholder="Nombre del parametrizador")
    ss.usuario = usuario
    st.divider()

    # Estado de bases
    est = kb.estado_bases()
    bases_ok = all(r == "SÍ" for r in est.CARGADA)
    if bases_ok:
        info_c = kb.info_cache()
        st.markdown(f"""<div style='background:#1E293B;border:1px solid #334155;border-left:3px solid #10B981;
                        border-radius:8px;padding:10px 12px;font-size:.78rem;'>
            <div style='font-weight:600;color:#F8FAFC;'>Bases activas</div>
            <div style='color:#CBD5E1;margin-top:2px;'>{info_c.get('total_registros','?')} registros</div>
            <div style='color:#64748B;font-size:.7rem;margin-top:2px;'>{str(info_c.get('creado',''))[:16]}</div>
        </div>""", unsafe_allow_html=True)
    else:
        st.markdown("""<div style='background:#1E293B;border:1px solid #334155;border-left:3px solid #F59E0B;
                        border-radius:8px;padding:10px 12px;font-size:.78rem;'>
            <div style='font-weight:600;color:#F8FAFC;'>Bases pendientes</div>
            <div style='color:#CBD5E1;margin-top:2px;'>Ve a la pestaña Bases</div>
        </div>""", unsafe_allow_html=True)
    st.divider()

    # IA
    provs = ia.proveedores_disponibles()
    if provs:
        if ss.get("ia_proveedor") not in provs:
            ss.ia_proveedor = provs[0]
        proveedor = st.selectbox("Agente IA", provs, key="ia_proveedor")
        modelo_lbl = config.NVIDIA_MODEL if proveedor == "NVIDIA NIM" else config.OPENROUTER_MODEL
        st.markdown(f"<span class='badge-ok'>Activo · {proveedor}</span>"
                    f"<div style='font-size:.71rem;color:#94A3B8;margin-top:5px;'>{modelo_lbl}</div>",
                    unsafe_allow_html=True)
    else:
        proveedor = None
        st.markdown("""<div style='background:#1E293B;border:1px solid #334155;border-left:3px solid #94A3B8;
                        border-radius:8px;padding:8px 12px;font-size:.76rem;color:#CBD5E1;'>
            IA sin configurar<br><span style='color:#94A3B8;'>Agrega <code>OPENROUTER_API_KEY</code> o <code>NVIDIA_API_KEY</code></span>
        </div>""", unsafe_allow_html=True)

    st.divider()
    st.markdown("<div style='font-size:.69rem;color:#64748B;text-align:center;'>CUPS 2026 · datos.gov.co</div>",
                unsafe_allow_html=True)

hay_base = all(r == "SÍ" for r in kb.estado_bases().CARGADA)
B = cargar_base(kb.info_cache().get("creado")) if hay_base else None

# ================================ PANTALLA COMPLETA ================================
if ss.get("fullscreen_vista") and ss.get("A") is not None:
    A_fs = ss["A"]
    CMP_fs = ss.get("CMP")
    meta_fs = ss.get("meta_param", {})
    nit_fs = meta_fs.get("nit", "")
    nom_fs = meta_fs.get("nombre", "")
    mod_fs = extraer_modificados(A_fs, ss.get("A_original"), CMP_fs)

    vistas_disp = ["Modificados", "Anexo transformado"]
    if CMP_fs is not None and not CMP_fs.empty:
        vistas_disp.append("Cruce HAM")
    vista_map = {"modificados": "Modificados", "anexo": "Anexo transformado", "cruce_ham": "Cruce HAM"}
    vista_def = vista_map.get(ss.get("fullscreen_vista"), "Modificados")
    if vista_def not in vistas_disp:
        vista_def = "Modificados"

    c_t, c_sel, c_x, c_c, c_exit = st.columns([2.6, 1.4, 1.2, 1.0, 1.3])
    c_t.markdown(f"<div style='font-size:1.15rem;font-weight:700;color:#0F172A;padding-top:4px;'>"
                 f"Vista en pantalla completa · {nit_fs or 'Anexo'} {nom_fs}</div>", unsafe_allow_html=True)
    vista_actual = c_sel.selectbox("Vista", vistas_disp, index=vistas_disp.index(vista_def), label_visibility="collapsed")
    ss.fullscreen_vista = {"Modificados": "modificados", "Anexo transformado": "anexo", "Cruce HAM": "cruce_ham"}[vista_actual]

    df_fs = mod_fs if vista_actual == "Modificados" else (A_fs if vista_actual == "Anexo transformado" else CMP_fs.drop(columns=["FILA_ANALISIS"], errors="ignore"))
    f1, f2 = st.columns([2.5, 1.5])
    q_fs = f1.text_input("Buscar en la tabla", placeholder="Filtrar por código, descripción o observación…", label_visibility="collapsed")
    df_ver = df_fs.copy()
    if vista_actual == "Modificados" and not df_ver.empty:
        origenes = sorted({x for x in df_ver["ORIGEN_CAMBIO"].dropna().astype(str)})
        ori_sel = f2.multiselect("Tipo de modificación", origenes, default=[], placeholder="Todos los tipos de cambio", label_visibility="collapsed")
        if ori_sel:
            df_ver = df_ver[df_ver["ORIGEN_CAMBIO"].isin(ori_sel)]
    if q_fs.strip() and not df_ver.empty:
        mask = df_ver.astype(str).apply(lambda col: col.str.contains(q_fs.strip(), case=False, na=False)).any(axis=1)
        df_ver = df_ver[mask]

    nom_base = f"MODIFICADOS_{nit_fs or 'ANEXO'}"
    if vista_actual == "Modificados":
        xlsx_bytes = exportar_modificados_excel(df_ver, nit_fs, nom_fs, CMP_fs)
        c_x.download_button("Descargar Excel", xlsx_bytes, file_name=f"{nom_base}.xlsx", mime=XLSX, type="primary", width="stretch")
    else:
        _b = BytesIO()
        df_ver.to_excel(_b, index=False)
        c_x.download_button("Descargar Excel", _b.getvalue(), file_name=f"{vista_actual.lower().replace(' ', '_')}_{nit_fs or 'anexo'}.xlsx", mime=XLSX, type="primary", width="stretch")
    c_c.download_button("Descargar CSV", df_ver.to_csv(index=False).encode("utf-8-sig"),
                        file_name=f"{vista_actual.lower().replace(' ', '_')}_{nit_fs or 'anexo'}.csv", mime="text/csv", width="stretch")
    if c_exit.button("Salir pantalla completa", width="stretch"):
        ss.fullscreen_vista = None
        st.rerun()

    st.caption(f"Mostrando {min(len(df_ver), config.MAX_FILAS_VISTA)} de {len(df_fs)} registros en **{vista_actual}**"
               + (f" (vista limitada a {config.MAX_FILAS_VISTA:,} filas)".replace(",", ".")
                  if len(df_ver) > config.MAX_FILAS_VISTA else "") + ".")
    st.dataframe(df_ver.head(config.MAX_FILAS_VISTA), width="stretch", height=680, hide_index=True)
    st.stop()

ui.render_hero(hay_base, kb.info_cache() if hay_base else {}, proveedor)

tabs = st.tabs(["Parametrizar", "Contratos", "Bases", "Glosas",
                "Buscador", "INVIMA", "Agente IA", "Historial", "🩺 Diagnóstico"])
t_param, t_contr, t_bases, t_glosas, t_busc, t_invima, t_chat, t_hist, t_diag = tabs

# ================================ BASES ================================
with t_bases:
    ui.section_header("bases", "Bases de búsqueda",
                      "Tablas oficiales y maestras contra las que se cruza cada código y descripción.")
    c_tab, c_fig = st.columns([3, 2])
    with c_tab:
        st.dataframe(est.drop(columns=["CLAVE"]), width="stretch", hide_index=True)
    with c_fig:
        ui.render_figuras_bases(est)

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
                D.notificar("Construcción de bases", e, contexto={"ruta": str(destino)})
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
                D.notificar("Actualizar base", e, contexto={"componente": comp})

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

# ================================ CONTRATOS ================================
with t_contr:
    ui.section_header("contratos", "Contratos y otrosí",
                      "Consulta por NIT, razón social o número de contrato en la matriz de contratación.")
    if B is None:
        st.warning("⚠️ Primero debes construir o cargar las bases en la pestaña **📚 Bases de búsqueda**.")
    else:
        st.caption("Busca por **NIT**, **nombre del prestador** o pega los **números de contrato** (uno por línea, con comas o 'CONTRATO No. ...').")
        with st.form("form_contratos"):
            c1, c2 = st.columns([1, 1])
            nit_busq = c1.text_input("🔎 Buscar todos los contratos por NIT o nombre", ss.get("nit_busq", ""),
                                     placeholder="Ej: 900358922  o  900.358.922-1  o  CLINICA DE LA COSTA")
            txt = c2.text_area("…o pega números de contrato (o varios NITs)", ss.get("txt_contratos", ""), height=90,
                               placeholder="20001S50060873-24\n20001C50060874-24")
            buscar_c = st.form_submit_button("🔍 Consultar en la matriz", type="primary", width="stretch")

        if buscar_c:
            lista = CT.extraer_contratos(txt)
            # También permitir pegar NITs línea por línea en el área de texto
            for linea in (txt or "").splitlines():
                lin = linea.strip()
                if lin and not CT.extraer_contratos(lin):
                    P_lin = buscar_prestador(B, lin)
                    if len(P_lin):
                        lista += [c for c in P_lin["NUMERO_CONTRATO"].drop_duplicates() if c not in lista]
            if nit_busq.strip():
                P = buscar_prestador(B, nit_busq.strip())
                lista += [c for c in P["NUMERO_CONTRATO"].drop_duplicates() if c not in lista]
            ss.txt_contratos = txt
            ss.nit_busq = nit_busq
            ss.CI = CT.consultar(B, lista) if lista else pd.DataFrame()
            ss.CI_buscado = True

        CI = ss.get("CI")
        if ss.get("CI_buscado") and (CI is None or not len(CI)):
            st.warning("⚠️ No se encontraron contratos en la matriz para ese NIT, nombre o número de contrato.")
        elif CI is not None and len(CI):
            enc = CI[CI.ENCONTRADO == "SÍ"]
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Contratos consultados", len(CI))
            m2.metric("Encontrados", len(enc))
            m3.metric("Con otrosí", int((enc.get("TIENE_OTROSI", pd.Series(dtype=str)) == "SÍ").sum()))
            m4.metric("Vencidos", int((enc.get("VIGENTE_HOY", pd.Series(dtype=str)) == "NO").sum()))
            ui.render_figuras_contratos(CI)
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
        ui.section_header("parametrizar", "Parametrizar anexo tarifario",
                          "Homologa códigos CUPS/CUMS, redondea tarifas, cruza contra HAM y genera el 17.ANEX.")
        if B is None:
            st.warning("⚠️ Primero debes construir o cargar las bases en la pestaña **📚 Bases de búsqueda**.")
            raise _Salir()

        # ---------- Paso 1: anexo ----------
        paso("Paso 1 · Anexo tarifario del prestador")
        arch = st.file_uploader("Adjunta el anexo tal como lo envió el prestador", type=["xlsx", "xls", "xlsm", "csv"],
                                key="anexo")
        if arch is None:
            st.info("Adjunta un anexo para empezar. Opcional: carga los contratos en la pestaña 📄 Contratos.")
            raise _Salir()
        if ss.get("anexo_nombre") != arch.name:
            try:
                desc_anexo = AX.abrir_anexo(arch)
            except Exception as e:  # noqa: BLE001
                D.registrar("Abrir anexo", e, contexto={"archivo": arch.name})
                try:
                    hojas_rep, rep = D.reparar_archivo_anexo(arch)
                    crudo = pd.concat(list(hojas_rep.values()), ignore_index=True)
                    buf_rep = BytesIO(crudo.to_csv(index=False, header=False).encode("utf-8-sig"))
                    desc_anexo = AX.abrir_anexo(buf_rep, nombre=f"{Path(arch.name).stem}.csv")
                    D.registrar("Abrir anexo", None, nivel="AVISO", reparacion=rep,
                                contexto={"archivo": arch.name, "hojas": list(hojas_rep)})
                    st.warning(f"🔧 Reparación aplicada: {rep}")
                except Exception as e2:  # noqa: BLE001
                    D.notificar("Abrir anexo", e2, contexto={"archivo": arch.name})
                    raise _Salir()
            ss.update(anexo_nombre=arch.name, desc_anexo=desc_anexo, hoja_anexo=None, info_anexo=None,
                      avisos_anexo=None, A=None, CMP=None, IA={}, volumen_meta=None, volumen_cmp=None,
                      volumen_xlsx=None, volumen_mod=None, volumen_cmp_csv=None)
        desc = ss.desc_anexo
        c1, c2 = st.columns([2, 1])
        hoja = c1.selectbox("Hoja con las tarifas", desc["hojas"],
                            index=desc["hojas"].index(ss.get("hoja_anexo")) if ss.get("hoja_anexo") in desc["hojas"] else 0)
        if ss.get("hoja_anexo") != hoja:
            ss.update(hoja_anexo=hoja, info_anexo=None)
        if ss.get("info_anexo") is None:
            with st.spinner("Inspeccionando encabezados y columnas…"):
                try:
                    info = AX.inspeccionar(desc["archivo"], desc["tipo"], hoja, base=B)
                except Exception as e:  # noqa: BLE001
                    D.notificar("Inspección del anexo", e, contexto={"archivo": arch.name, "hoja": hoja})
                    raise _Salir()
                ss.info_anexo = info
        info = ss.info_anexo
        fila_enc = c2.number_input("Fila de encabezados (0 = primera)", 0, 10000, int(info["fila_enc"]),
                                   key=f"fila_enc_{arch.name}_{hoja}")
        if fila_enc != int(info["fila_enc"]):
            with st.spinner("Releyendo encabezados…"):
                try:
                    info = AX.inspeccionar(desc["archivo"], desc["tipo"], hoja, fila_enc=int(fila_enc), base=B)
                except Exception as e:  # noqa: BLE001
                    D.notificar("Inspección del anexo", e, contexto={"archivo": arch.name, "fila_enc": fila_enc})
                    raise _Salir()
                ss.info_anexo = info
        columnas, sug, avisos = info["columnas"], info["sugerencias"], info["avisos"]
        filas_est = int(info["filas_estimadas"])
        volumen = filas_est >= config.UMBRAL_VOLUMEN
        op = [NINGUNA] + list(columnas)
        c1, c2, c3 = st.columns(3)
        col_cod = c1.selectbox("Columna CÓDIGO", op, op.index(sug["codigo"]) if sug.get("codigo") in op else 0)
        col_des = c2.selectbox("Columna DESCRIPCIÓN", op, op.index(sug["descripcion"]) if sug.get("descripcion") in op else 0)
        col_tar = c3.selectbox("Columna TARIFA", op, op.index(sug["tarifa"]) if sug.get("tarifa") in op else 0)
        col_cod_e = None if col_cod == NINGUNA else col_cod
        col_des_e = None if col_des == NINGUNA else col_des
        col_tar_e = None if col_tar == NINGUNA else col_tar
        if avisos:
            for av in avisos:
                st.warning(f"**{av['TIPO']}** · {av['COLUMNA']}: {av['DETALLE']} → {av['REPARACION']}")
            firma = [(a["TIPO"], a["COLUMNA"], a["REPARACION"]) for a in avisos]
            if ss.get("avisos_anexo") != firma:
                for av in avisos:
                    D.registrar("Saneamiento de anexo", None, nivel="AVISO",
                                contexto={"archivo": arch.name, "hoja": hoja, "columna": av["COLUMNA"]},
                                reparacion=av["REPARACION"])
                ss.avisos_anexo = firma
        st.caption(f"Filas estimadas: **{filas_est:,}** · capacidad máxima **{config.CAPACIDAD_MAX_TECNOLOGIAS:,}**"
                   .replace(",", ".") + (" · **Modo alto volumen** (bloques de "
                                         f"{config.CHUNK_TECNOLOGIAS:,})".replace(",", ".") if volumen else ""))
        items = extraer_items(info["muestra"], col_cod_e, col_des_e, col_tar_e)
        with st.expander(f"Ver muestra del anexo ({len(items)} ítems)"):
            st.dataframe(items.head(config.MAX_FILAS_VISTA), width="stretch", hide_index=True)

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
        nit_ham = ""
        if HT is not None and hs.get("contrato"):
            contratos_ham = sorted({CT.extraer_contratos(texto(x))[0] if CT.extraer_contratos(texto(x)) else texto(x).upper()
                                    for x in HT[hs["contrato"]] if texto(x)})
        if HT is not None and hs.get("nit"):
            nits_h = [limpiar_nit(x) for x in HT[hs["nit"]] if limpiar_nit(x)]
            if nits_h:
                nit_ham = nits_h[0]
        pre = ss.get("contratos_sel") or CT.extraer_contratos(arch.name) or contratos_ham
        nit_def, nom_def = ss.get("nit_sel", ""), ss.get("nombre_sel", "")
        if not nit_def:
            info = CT.consultar(B, pre) if pre else pd.DataFrame()
            if len(info) and (info.ENCONTRADO == "SÍ").any():
                e = info[info.ENCONTRADO == "SÍ"].iloc[0]
                nit_def, nom_def = e.NIT, e.RAZON_SOCIAL
            else:
                P = buscar_prestador(B, Path(arch.name).stem)
                if not len(P) and nit_ham:
                    P = buscar_prestador(B, nit_ham)
                if len(P):
                    nit_def, nom_def = P.NIT.iloc[0], P.RAZON_SOCIAL.iloc[0]
                    pre = pre or CT.contratos_del_nit(B, nit_def)
                elif nit_ham:
                    nit_def = nit_ham
        c1, c2 = st.columns([1, 2])
        nit = c1.text_input("NIT", nit_def)
        nombre = c2.text_input("Nombre del prestador", nom_def)
        opciones = sorted(set(pre) | set(CT.contratos_del_nit(B, nit) if nit else []) | set(contratos_ham))
        def_contratos = [c for c in (contratos_ham if (HT is not None and contratos_ham and not ss.get("contratos_sel")) else pre) if c in opciones]
        contratos = st.multiselect("Contratos a los que aplica el anexo", opciones, default=def_contratos)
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
            try:
                with st.spinner("Buscando códigos vigentes, subcódigos y cruzando con HAM…"):
                    TH = tabla_ham(HT, hs, nit) if HT is not None and hs.get("codigo") and hs.get("tarifa") else None
                    if TH is not None and TH.empty and nit:
                        TH_sin_nit = tabla_ham(HT, hs, None)
                        if len(TH_sin_nit):
                            st.warning(f"⚠️ El NIT `{nit}` no coincidió en el archivo HAM; se comparará usando todos los registros del archivo HAM ({len(TH_sin_nit)} filas).")
                            TH = TH_sin_nit
                    contratos_cruce = contratos or (sorted(TH["CONTRATO"].unique()) if TH is not None and len(TH) else [])
                    if volumen:
                        barra = st.progress(0.0, text="Procesando por bloques…")

                        def _avance(n, num_bloque):
                            barra.progress(min(n / config.CAPACIDAD_MAX_TECNOLOGIAS, 0.99),
                                           text=f"Procesando {n:,} ítems · bloque {num_bloque}".replace(",", "."))

                        meta = procesar_volumen(B, desc["archivo"], desc["tipo"], hoja, int(fila_enc),
                                                columnas, col_cod_e, col_des_e, col_tar_e,
                                                equivalencias=EQ.indice(nit), clave=arch.name,
                                                callback=_avance)
                        cmp_cnt, cmp_files = {}, []
                        if TH is not None and len(TH) and contratos_cruce:
                            cmp_iter = iterar_comparacion_ham(iterar_analisis_volumen(meta), TH, contratos_cruce, B)
                            cmp_cnt, cmp_files = resumir_comparativo_iter(cmp_iter, meta["carpeta"])
                        barra.empty()
                        if meta["limitado"]:
                            st.warning(f"⚠️ Se alcanzó la capacidad máxima de {config.CAPACIDAD_MAX_TECNOLOGIAS:,} tecnologías."
                                       .replace(",", "."))
                        ss.update(A=meta["vista"], A_original=None, TH=TH, CMP=None, IA={},
                                  contratos_cruce=contratos_cruce, volumen_meta=meta,
                                  volumen_cmp={"contadores": cmp_cnt, "archivos": cmp_files},
                                  volumen_xlsx=None, volumen_mod=None, volumen_cmp_csv=None,
                                  meta_param={"nit": nit, "nombre": nombre, "contratos": contratos_cruce})
                        H.agregar(ss.get("usuario"), "Procesar anexo (alto volumen)",
                                  f"{arch.name} | NIT {nit} | items={meta['filas']} | contratos={','.join(contratos_cruce[:3])}")
                    else:
                        bloques_items = list(AX.iterar_items(desc["archivo"], desc["tipo"], hoja, int(fila_enc),
                                                             columnas, col_cod_e, col_des_e, col_tar_e,
                                                             chunk_size=config.CHUNK_TECNOLOGIAS,
                                                             max_items=config.CAPACIDAD_MAX_TECNOLOGIAS))
                        items_full = (pd.concat(bloques_items, ignore_index=True) if bloques_items
                                      else pd.DataFrame(columns=["FILA", "CODIGO_ANEXO", "DESCRIPCION_ANEXO", "TARIFA_ANEXO"]))
                        A = analizar(B, items_full, EQ.indice(nit))
                        CMP = None
                        if TH is not None and len(TH) and contratos_cruce:
                            CMP = comparar_anexo_vs_ham(A, TH, contratos_cruce, B)
                            if auto_ham and (CMP.ACCION == "USAR CÓDIGO HAM").any():
                                A = reaplicar_codigos(B, aplicar_codigos_ham(A, CMP, TH))
                                CMP = comparar_anexo_vs_ham(A, TH, contratos_cruce, B)
                        ss.update(A=A, TH=TH, CMP=CMP, A_original=A.copy(), IA={}, volumen_meta=None,
                                  contratos_cruce=contratos_cruce,
                                  meta_param={"nit": nit, "nombre": nombre, "contratos": contratos_cruce})
                        H.agregar(ss.get("usuario"), "Procesar anexo",
                                  f"{arch.name} | NIT {nit} | items={len(A)} | contratos={','.join(contratos_cruce[:3])}")
            except Exception as e:  # noqa: BLE001
                D.notificar("Procesar anexo", e, contexto={"archivo": arch.name, "hoja": hoja, "nit": nit})

        A = ss.get("A")
        if A is None:
            raise _Salir()
        TH, CMP = ss.get("TH"), ss.get("CMP")
        VM = ss.get("volumen_meta")
        if VM:
            paso("Resultado · Alto volumen")
            cmp_info = ss.get("volumen_cmp") or {}
            cmp_cnt = cmp_info.get("contadores", {})
            cmp_files = cmp_info.get("archivos", [])
            cols_mod = ["FILA", "ORIGEN_CAMBIO", "CODIGO_ANEXO", "CODIGO_SISTEMA", "CODIGO_FINAL",
                        "DESCRIPCION_ANEXO", "DESCRIPCION_HAM", "TARIFA_ANEXO", "TARIFA_REDONDEADA",
                        "DIF_TARIFA", "ESTADO_CODIGO", "FUENTE", "OBSERVACION"]
            m = st.columns(5)
            m[0].metric("Ítems", VM["filas"])
            m[1].metric("Modificados", VM["cambios"])
            m[2].metric("Revisar", VM["revisar"])
            m[3].metric("OK HAM", cmp_cnt.get("OK", 0))
            m[4].metric("Parametrizar", cmp_cnt.get("PARAMETRIZAR", 0))
            st.caption("Procesamiento por bloques en disco. La edición manual y el agente IA están disponibles "
                       f"para anexos menores a {config.UMBRAL_VOLUMEN:,} ítems.".replace(",", "."))
            c_gen, c_x, c_csv = st.columns(3)
            if c_gen.button("📦 Generar 17.ANEX completo", type="primary", width="stretch"):
                contratos_eff = contratos or ss.get("contratos_cruce") or []
                if not contratos_eff or not nit:
                    st.warning("Faltan el NIT o los contratos (Paso 3).")
                else:
                    with st.spinner("Generando 17.ANEX por bloques…"):
                        try:
                            idx_ham = indice_ham(TH) if TH is not None else None
                            tec_iter = armar_17anex_bloques(iterar_analisis_volumen(VM), nit, nombre,
                                                            contratos_eff, cont_otrosi, referente, idx_ham)
                            R = resumen_volumen(VM, nit, nombre, contratos_eff, cmp_cnt)
                            cmp_iter = (pd.read_parquet(p) for p in cmp_files) if cmp_files else None
                            ss.volumen_xlsx = exportar_excel_bloques(tec_iter, iterar_analisis_volumen(VM),
                                                                     R, cmp_iter, CI_sel)
                        except Exception as e:  # noqa: BLE001
                            D.notificar("Generar 17.ANEX (alto volumen)", e)
            if ss.get("volumen_xlsx"):
                c_x.download_button("⬇️ Descargar 17.ANEX", ss.volumen_xlsx,
                                    file_name=nombre_salida(nit, nombre), mime=XLSX,
                                    type="primary", width="stretch")
            if st.button("📝 Preparar modificados y cruce CSV", width="stretch"):
                with st.spinner("Generando archivos por bloques…"):
                    ss.volumen_mod = iterar_csv_bloques(
                        (extraer_modificados(b) for b in iterar_analisis_volumen(VM)), cols_mod)
                    if cmp_files:
                        ss.volumen_cmp_csv = iterar_csv_bloques((pd.read_parquet(p) for p in cmp_files),
                                                                ["FILA_ANALISIS", "CONTRATO", "CODIGO",
                                                                 "DESCRIPCION", "TARIFA_ANEXO", "TARIFA_HAM",
                                                                 "CODIGO_HAM_SUGERIDO", "ACCION", "RESULTADO"])
            if ss.get("volumen_mod"):
                c_x.download_button("⬇️ Modificados (.csv)", ss.volumen_mod,
                                    file_name=f"MODIFICADOS_{nit or 'ANEXO'}.csv", mime="text/csv", width="stretch")
            if ss.get("volumen_cmp_csv"):
                c_csv.download_button("⬇️ Cruce HAM (.csv)", ss.volumen_cmp_csv,
                                      file_name="cruce_ham.csv", mime="text/csv", width="stretch")
            st.caption(f"Vista de los primeros {min(len(A), config.MAX_FILAS_VISTA):,} de {VM['filas']:,} ítems"
                       .replace(",", "."))
            st.dataframe(A.head(config.MAX_FILAS_VISTA), width="stretch", height=440, hide_index=True)
            raise _Salir()

        MOD = extraer_modificados(A, ss.get("A_original"), CMP)

        # ---------- Resultados ----------
        paso("Resultado")
        cnt = CMP.ACCION.value_counts() if CMP is not None else pd.Series(dtype=int)
        m = st.columns(7)
        m[0].metric("Ítems", len(A))
        m[1].metric("Modificados", len(MOD))
        m[2].metric("OK", int(cnt.get("OK", 0)))
        m[3].metric("Parametrizar", int(cnt.get("PARAMETRIZAR", 0)))
        m[4].metric("Tarifa", int(cnt.get("ACTUALIZAR TARIFA", 0)))
        m[5].metric("Eliminar", int(cnt.get("ELIMINAR", 0)))
        m[6].metric("Revisar", int((A.REVISAR == "SI").sum()))

        bar_fs1, bar_fs2, bar_fs3 = st.columns([1.4, 1.3, 1.3])
        if bar_fs1.button("Pantalla completa · Modificados", type="primary", width="stretch", key="btn_fs_top"):
            ss.meta_param = {"nit": nit, "nombre": nombre, "contratos": contratos or ss.get("contratos_cruce") or []}
            ss.fullscreen_vista = "modificados"
            st.rerun()
        bar_fs2.download_button(
            f"Descargar modificados (.xlsx · {len(MOD)})",
            exportar_modificados_excel(MOD, nit, nombre, CMP),
            file_name=f"MODIFICADOS_{nit or 'ANEXO'}.xlsx",
            mime=XLSX,
            width="stretch",
            key="dl_mod_xlsx_top",
        )
        bar_fs3.download_button(
            f"Descargar modificados (.csv · {len(MOD)})",
            MOD.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"MODIFICADOS_{nit or 'ANEXO'}.csv",
            mime="text/csv",
            width="stretch",
            key="dl_mod_csv_top",
        )

        ui.render_figuras_parametrizacion(A, CMP)
        if CMP is None:
            st.info("Sin reporte HAM: solo se transformó el anexo (códigos vigentes y redondeo). "
                    "Adjunta el servicio por contrato HAM para saber qué parametrizar o eliminar.")

        r1, r_mod, r2, r3, r4, r5, r6 = st.tabs([
            "Anexo transformado", f"Modificados ({len(MOD)})", "Parametrizar",
            "Actualizar tarifa", "Eliminar de HAM", "Revisar", "17.ANEX",
        ])
        with r_mod:
            st.caption("Detalle de todos los ítems con código homologado, editado manualmente, subcódigo asignado o tarifa ajustada.")
            if MOD.empty:
                st.info("No hubo modificaciones respecto al anexo original.")
            else:
                mk1, mk2, mk3, mk4 = st.columns(4)
                mk1.metric("Total modificados", len(MOD))
                mk2.metric("Código modificado", int((MOD["CODIGO_ANEXO"].str.upper() != MOD["CODIGO_FINAL"].str.upper()).sum()))
                mk3.metric("Tarifa ajustada", int(MOD["ORIGEN_CAMBIO"].str.contains("Tarifa", na=False).sum()))
                mk4.metric("Editado en revisión", int(MOD["ORIGEN_CAMBIO"].str.contains("Editado", na=False).sum()))

                fm1, fm2 = st.columns([2, 1.5])
                q_mod = fm1.text_input("Filtrar modificados", placeholder="Código, descripción u observación…", key="q_mod_tab")
                ori_opts = sorted({x for x in MOD["ORIGEN_CAMBIO"].dropna().astype(str)})
                ori_tab = fm2.multiselect("Tipo de cambio", ori_opts, default=[], placeholder="Todos", key="ori_mod_tab")
                MOD_ver = MOD.copy()
                if ori_tab:
                    MOD_ver = MOD_ver[MOD_ver["ORIGEN_CAMBIO"].isin(ori_tab)]
                if q_mod.strip():
                    mask_m = MOD_ver.astype(str).apply(lambda col: col.str.contains(q_mod.strip(), case=False, na=False)).any(axis=1)
                    MOD_ver = MOD_ver[mask_m]

                if len(MOD_ver) > config.MAX_FILAS_VISTA:
                    st.caption(f"Vista limitada a {config.MAX_FILAS_VISTA:,} de {len(MOD_ver):,} filas"
                               .replace(",", "."))
                st.dataframe(MOD_ver.head(config.MAX_FILAS_VISTA), width="stretch", height=440, hide_index=True)
                bm1, bm2, bm3 = st.columns(3)
                if bm1.button("Abrir en pantalla completa", type="primary", width="stretch", key="btn_fs_tab"):
                    ss.meta_param = {"nit": nit, "nombre": nombre, "contratos": contratos or ss.get("contratos_cruce") or []}
                    ss.fullscreen_vista = "modificados"
                    st.rerun()
                bm2.download_button(
                    "Descargar Excel (.xlsx)",
                    exportar_modificados_excel(MOD_ver, nit, nombre, CMP),
                    file_name=f"MODIFICADOS_{nit or 'ANEXO'}.xlsx",
                    mime=XLSX,
                    width="stretch",
                    key="dl_mod_xlsx_tab",
                )
                bm3.download_button(
                    "Descargar CSV (.csv)",
                    MOD_ver.to_csv(index=False).encode("utf-8-sig"),
                    file_name=f"MODIFICADOS_{nit or 'ANEXO'}.csv",
                    mime="text/csv",
                    width="stretch",
                    key="dl_mod_csv_tab",
                )
        with r1:
            st.caption("Corrige **CODIGO_FINAL** si hace falta y presiona *Recalcular*.")
            rc1, rc2 = st.columns([3, 1.2])
            solo = rc1.toggle("Ver solo lo que hay que revisar", value=False)
            if rc2.button("Pantalla completa · Anexo", width="stretch", key="btn_fs_anexo"):
                ss.meta_param = {"nit": nit, "nombre": nombre, "contratos": contratos or ss.get("contratos_cruce") or []}
                ss.fullscreen_vista = "anexo"
                st.rerun()
            vista = A[A.REVISAR == "SI"] if solo else A
            if len(vista) > config.MAX_FILAS_EDITOR:
                st.caption(f"Editor limitado a {config.MAX_FILAS_EDITOR:,} de {len(vista):,} filas; "
                           "usa las equivalencias para correcciones masivas.".replace(",", "."))
            ed = st.data_editor(vista.head(config.MAX_FILAS_EDITOR), width="stretch", hide_index=True, key="editor",
                                disabled=[c for c in A.columns if c != "CODIGO_FINAL"],
                                column_config={"ALTERNATIVAS": st.column_config.TextColumn(width="large"),
                                               "OBSERVACION": st.column_config.TextColumn(width="large")})
            A.loc[ed.index, "CODIGO_FINAL"] = ed["CODIGO_FINAL"]
            c1, c2, c3 = st.columns(3)
            if c1.button("🔁 Recalcular con mis correcciones", width="stretch"):
                A = reaplicar_codigos(B, A)
                ss.A = A
                contratos_eff = contratos or ss.get("contratos_cruce") or []
                if TH is not None and contratos_eff:
                    ss.CMP = comparar_anexo_vs_ham(A, TH, contratos_eff, B)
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
                    contratos_eff = contratos or ss.get("contratos_cruce") or []
                    if TH is not None and contratos_eff:
                        ss.CMP = comparar_anexo_vs_ham(ss.A, TH, contratos_eff, B)
                    st.rerun()

        def _lista(accion, vacio, nombre_csv="cruce_ham.csv"):
            if CMP is None:
                st.info("Adjunta el reporte HAM para ver esta lista.")
                return
            sub = CMP[CMP.ACCION == accion].drop(columns=["FILA_ANALISIS"])
            if sub.empty:
                st.success(vacio)
            else:
                if len(sub) > config.MAX_FILAS_VISTA:
                    st.caption(f"Vista limitada a {config.MAX_FILAS_VISTA:,} de {len(sub):,} filas"
                               .replace(",", "."))
                st.dataframe(sub.head(config.MAX_FILAS_VISTA), width="stretch", hide_index=True)
                st.download_button(f"⬇️ Descargar {nombre_csv} ({len(sub)} filas)",
                                   sub.to_csv(index=False).encode("utf-8-sig"),
                                   file_name=nombre_csv, mime="text/csv")

        with r2:
            st.caption("Están en el anexo con código vigente pero **no están en HAM** para ese contrato.")
            _lista("PARAMETRIZAR", "Nada por parametrizar 🎉", "parametrizar_en_ham.csv")
        with r3:
            st.caption("Están en HAM pero con una **tarifa distinta** a la del anexo (ya redondeada).")
            _lista("ACTUALIZAR TARIFA", "Todas las tarifas de HAM coinciden con el anexo.", "actualizar_tarifa_ham.csv")
        with r4:
            st.caption("Están en HAM pero **no están en el anexo**: sobran y se deben **eliminar / inactivar**.")
            _lista("ELIMINAR", "En HAM no sobra nada.", "inactivar_eliminar_de_ham.csv")
        with r5:
            st.caption("Ítems del anexo sin código vigente claro (eliminados, desagregados, sin código).")
            _lista("REVISAR", "Nada pendiente por revisar en el cruce.")
            st.dataframe(A[A.REVISAR == "SI"].head(config.MAX_FILAS_VISTA)[
                ["FILA", "CODIGO_ANEXO", "DESCRIPCION_ANEXO", "CODIGO_FINAL", "ESTADO_CODIGO",
                 "OBSERVACION", "ALTERNATIVAS"]], width="stretch", hide_index=True)
        with r6:
            contratos_eff = contratos or ss.get("contratos_cruce") or []
            if not contratos_eff or not nit:
                st.warning("Faltan el NIT o los contratos (Paso 3).")
            else:
                A2 = reaplicar_codigos(B, A)
                idx_ham = indice_ham(TH) if TH is not None else None
                TEC = armar_17anex(A2, nit, nombre, contratos_eff, cont_otrosi, referente, idx_ham)
                CMP2 = comparar_anexo_vs_ham(A2, TH, contratos_eff, B) if TH is not None else None
                R = resumen(A2, TEC, nit, nombre, contratos_eff, CMP2)
                if len(TEC) > config.MAX_FILAS_VISTA:
                    st.caption(f"Vista limitada a {config.MAX_FILAS_VISTA:,} de {len(TEC):,} filas"
                               .replace(",", "."))
                st.dataframe(TEC.head(config.MAX_FILAS_VISTA), width="stretch", hide_index=True)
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
    except Exception as e:  # noqa: BLE001
        D.notificar("Parametrizar", e, contexto={"archivo": ss.get("anexo_nombre", "")})

# ================================ GLOSAS ================================
with t_glosas:
    ui.section_header("glosas", "Glosas del cliente",
                      "Clasifica la causa de cada glosa y asigna el responsable comparando anexo y HAM.")
    if B is None:
        st.warning("⚠️ Primero debes construir o cargar las bases en la pestaña **📚 Bases de búsqueda**.")
    else:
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
            ui.render_figuras_glosas(PC)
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
    ui.section_header("buscador", "Buscador de códigos, CUMS y descripciones",
                      "Consulta códigos vigentes de cualquier año, subcódigos HAM o busca por descripción.")
    if B is None:
        st.warning("Primero debes construir o cargar las bases en la pestaña **Bases de busqueda**.")
    else:
        c1, c2 = st.columns(2)
        with c1:
            cods = st.text_area("Codigos de cualquier año (uno por linea)", "937300\n908416\nA10001\n890208NSP", height=150)
            if st.button("Buscar codigos", width="stretch"):
                filas = []
                for c in [x for x in cods.splitlines() if x.strip()]:
                    r = resolver_codigo(B, c)
                    filas.append({"CODIGO": c.strip(), "VIGENTE": r["codigo_vigente"], "TIPO": r["tipo"],
                                  "DESCRIPCION": r["descripcion_ham"], "ESTADO": r["estado_codigo"], "DETALLE": r["detalle"],
                                  "SUBCODIGOS": len(B.subs_por_base.get(r["codigo_vigente"], []))})
                ss.res_cod = pd.DataFrame(filas)
        with c2:
            q = st.text_input("Descripcion (CUPS / CUMS / insumos / otros)", "ACETAMINOFEN TABLETA")
            tipos = st.multiselect("Buscar en", ["CUPS", "SUBCODIGOS", "APOYO_LOGISTICO", "PAQUETE", "CUMS", "INSUMOS_DISPOSITIVOS"],
                                   ["CUPS", "SUBCODIGOS", "APOYO_LOGISTICO", "PAQUETE", "CUMS", "INSUMOS_DISPOSITIVOS"])
            if st.button("Buscar por descripcion", width="stretch"):
                if q:
                    ss.res_desc = pd.DataFrame(buscar_por_descripcion(B, q, 20, tipos),
                                               columns=["CODIGO", "DESCRIPCION", "TIPO", "PARECIDO_%"])
        if ss.get("res_cod") is not None:
            st.dataframe(ss.res_cod, width="stretch", hide_index=True)
            st.download_button("Descargar codigos (TXT)", ss.res_cod.to_csv(index=False, sep="\t").encode("utf-8-sig"),
                               file_name="busqueda_codigos.txt", mime="text/plain")
        if ss.get("res_desc") is not None:
            st.caption("Resultados por descripcion (incluye CUMS).")
            st.dataframe(ss.res_desc, width="stretch", hide_index=True)
            st.download_button("Descargar descripcion (TXT)", ss.res_desc.to_csv(index=False, sep="\t").encode("utf-8-sig"),
                               file_name="busqueda_descripcion.txt", mime="text/plain")
        sc = st.text_input("Ver subcodigos de un codigo (ej. 938303)")
        if sc:
            subs = B.subs_por_base.get(sc.strip().upper(), [])
            if subs:
                st.dataframe(pd.DataFrame([{"SUBCODIGO": s, **B.subcodigos[s]} for s in subs]), width="stretch", hide_index=True)
            else:
                st.info("No se encontraron subcodigos para ese codigo.")

        st.divider()
        st.markdown("**Cuadro de sugerencia rapida**")
        sug_q = st.text_input("Escribe una descripcion y te sugiero codigo", key="sug_q", placeholder="Ej: CONSULTA DE CONTROL MEDICINA GENERAL")
        if sug_q:
            sugs = buscar_por_descripcion(B, sug_q, 8, tipos)
            if sugs:
                sdf = pd.DataFrame(sugs, columns=["CODIGO", "DESCRIPCION", "TIPO", "PARECIDO_%"])
                st.dataframe(sdf, width="stretch", hide_index=True)
                mejor = sugs[0]
                st.success(f"Sugerido: {mejor[0]} ({mejor[2]}) - {mejor[1]} [{mejor[3]}%]")
            else:
                st.info("Sin sugerencias claras.")
# ================================ INVIMA ================================
with t_invima:
    ui.section_header("invima", "Consulta INVIMA",
                      "Verificación en tiempo real de CUM, registros sanitarios y dispositivos en datos.gov.co.")
    st.caption(
        "Consulta en tiempo real los datos oficiales del INVIMA a través del Portal de Datos Abiertos del Gobierno "
        f"([datos.gov.co]({invima.PORTAL_DATOS_GOV})). "
        f"Para consultas manuales avanzadas: "
        f"[Portal Registros Sanitarios INVIMA ↗]({invima.PORTAL_INVIMA_RS})"
    )

    # --- Modos de consulta ---
    modo = st.radio(
        "Tipo de consulta",
        ["🔬 Por CUM (expediente)", "📋 Por Registro Sanitario (RS)", "🔍 Por nombre / principio activo",
         "📦 Validación masiva de CUMs"],
        horizontal=True, label_visibility="collapsed",
    )
    st.divider()

    # ── Modo 1: Por CUM ───────────────────────────────────────────────────
    if modo == "🔬 Por CUM (expediente)":
        c1, c2, c3 = st.columns([3, 1, 1])
        cum_input = c1.text_input("CUM", placeholder="19933064-6  o  19933064",
                                  help="Formato: expediente-consecutivo (p.ej. 19903245-2) o solo el expediente")
        incluir_venc = c2.toggle("Incluir vencidos", value=False)
        buscar_cum = c3.button("🔎 Consultar", type="primary", use_container_width=True, key="btn_cum")

        if buscar_cum and cum_input:
            with st.spinner("Consultando datos.gov.co…"):
                try:
                    filas = invima.consultar_cum(cum_input, incluir_venc)
                    ss.inv_filas = filas
                    ss.inv_modo = "cum"
                except Exception as e:
                    st.error(f"Error de conexión: {e}")
                    ss.inv_filas = []

    # ── Modo 2: Por RS ────────────────────────────────────────────────────
    elif modo == "📋 Por Registro Sanitario (RS)":
        c1, c2 = st.columns([4, 1])
        rs_input = c1.text_input("Número de Registro Sanitario",
                                  placeholder="INVIMA 2020M-0019848  o  2020M-0019848")
        buscar_rs = c2.button("🔎 Consultar", type="primary", use_container_width=True, key="btn_rs")
        if buscar_rs and rs_input:
            with st.spinner("Consultando datos.gov.co…"):
                try:
                    filas = invima.consultar_registro_sanitario(rs_input)
                    ss.inv_filas = filas
                    ss.inv_modo = "rs"
                except Exception as e:
                    st.error(f"Error de conexión: {e}")
                    ss.inv_filas = []

    # ── Modo 3: Por nombre ────────────────────────────────────────────────
    elif modo == "🔍 Por nombre / principio activo":
        c1, c2, c3 = st.columns([3, 1, 1])
        nom_input = c1.text_input("Nombre de producto o principio activo",
                                   placeholder="ACETAMINOFEN  o  IBUPROFENO")
        solo_meds = c2.toggle("Solo medicamentos", value=False)
        buscar_nom = c3.button("🔎 Consultar", type="primary", use_container_width=True, key="btn_nom")
        if buscar_nom and nom_input:
            with st.spinner("Consultando datos.gov.co…"):
                try:
                    filas = invima.buscar_texto(nom_input, 60, solo_meds)
                    ss.inv_filas = filas
                    ss.inv_modo = "texto"
                except Exception as e:
                    st.error(f"Error de conexión: {e}")
                    ss.inv_filas = []

    # ── Modo 4: Validación masiva ─────────────────────────────────────────
    else:
        st.markdown("Pega una lista de CUMs (uno por línea) para verificar su estado de forma masiva.")
        lista_txt = st.text_area("Lista de CUMs", height=150, placeholder="19933064-6\n19903245-2\n12345678")
        if st.button("▶️ Validar todos", type="primary", use_container_width=True, key="btn_masivo"):
            cums_lista = [c.strip() for c in lista_txt.splitlines() if c.strip()]
            if cums_lista:
                bar = st.progress(0.0, text="Consultando INVIMA…")
                resultados_masivos = []
                for idx, c in enumerate(cums_lista, 1):
                    resultados_masivos.extend(invima.validar_lista_cums([c]))
                    bar.progress(idx / len(cums_lista), text=f"Consultando {c}…")
                bar.empty()
                df_masivo = pd.DataFrame(resultados_masivos)
                ss.inv_masivo = df_masivo
            else:
                st.warning("Escribe al menos un CUM.")

        if ss.get("inv_masivo") is not None:
            df_m = ss.inv_masivo
            c1, c2, c3 = st.columns(3)
            c1.metric("Total", len(df_m))
            c2.metric("Encontrados", int(df_m.RESULTADO.str.startswith("✅").sum()))
            c3.metric("No encontrados / Error", int((~df_m.RESULTADO.str.startswith("✅")).sum()))
            st.dataframe(
                df_m.drop(columns=["URL_PORTAL"]),
                width="stretch", hide_index=True,
                column_config={
                    "RESULTADO": st.column_config.TextColumn("Estado", width="medium"),
                    "VENCE": st.column_config.TextColumn("Vence"),
                }
            )
            datos_exp = df_m.to_csv(index=False).encode("utf-8-sig")
            st.download_button("⬇️ Exportar CSV", datos_exp, "validacion_invima.csv", "text/csv")

    # ── Resultados de modos 1-3 ───────────────────────────────────────────
    if modo != "📦 Validación masiva de CUMs" and ss.get("inv_filas") is not None:
        filas = ss.inv_filas
        err = [f for f in filas if "_error" in f]
        ok  = [f for f in filas if "_error" not in f]

        if err:
            st.error(f"⚠️ Error al consultar: {err[0].get('_error', 'desconocido')}")

        if not ok and not err:
            st.info("🔍 Sin resultados en las bases consultadas.")
            st.markdown(
                f"Puedes buscar directamente en el portal oficial: "
                f"[Consultar Registros Sanitarios INVIMA ↗]({invima.PORTAL_INVIMA_RS})",
                unsafe_allow_html=False,
            )
        elif ok:
            st.success(f"✅ {len(ok)} resultado(s) encontrado(s)")

            # Cards por resultado
            for f in ok[:10]:  # máximo 10 cards visuales
                fuente = f.get("_fuente", "")
                tipo   = f.get("_tipo", "")
                url_p  = f.get("_url_portal", invima.PORTAL_INVIMA_RS)

                if tipo == "medicamento":
                    producto   = f.get("producto", f.get("nombre", ""))
                    principio  = f.get("principioactivo", "")
                    rs         = f.get("registrosanitario", "")
                    estado_cum = f.get("estadocum", "")
                    vence      = str(f.get("fechavencimiento", ""))[:10]
                    titular    = f.get("titular", "")
                    fabricante = f.get("fabricante", "")
                    forma      = f.get("formafarmaceutica", "")
                    conc       = f.get("concentracion", "")
                    exp        = f.get("expediente", "")
                    consec     = f.get("consecutivocum", "")
                    cum_full   = f"{exp}-{consec}" if exp and consec else exp

                    badge = ("<span class='badge-ok'>VIGENTE</span>" if "VIGENTE" in str(estado_cum).upper()
                             else f"<span class='badge-err'>{estado_cum}</span>")
                    st.markdown(f"""
                    <div class='card'>
                      <div class='card-title'>💊 {producto} &nbsp; {badge}</div>
                      <div class='card-row'>🔬 Principio activo: <span>{principio}</span> &nbsp;|&nbsp; Forma: <span>{forma}</span> &nbsp;|&nbsp; Conc: <span>{conc}</span></div>
                      <div class='card-row'>🏷 CUM: <span>{cum_full}</span> &nbsp;|&nbsp; RS: <span>{rs}</span> &nbsp;|&nbsp; Vence: <span>{vence}</span></div>
                      <div class='card-row'>🏭 Titular: <span>{titular}</span> &nbsp;|&nbsp; Fabricante: <span>{fabricante}</span></div>
                      <div class='card-row'>📂 Fuente: <span>{fuente}</span></div>
                    </div>""", unsafe_allow_html=True)
                else:  # dispositivo
                    nombre_disp = f.get("nombredispositivo", f.get("nombre", ""))
                    rs_d        = f.get("numerors", "")
                    estado_d    = f.get("estado", "")
                    vence_d     = str(f.get("fechavencimientors", ""))[:10]
                    titular_d   = f.get("titular", "")
                    badge_d = ("<span class='badge-ok'>VIGENTE</span>" if "VIGENTE" in str(estado_d).upper()
                               else f"<span class='badge-warn'>{estado_d}</span>")
                    st.markdown(f"""
                    <div class='card'>
                      <div class='card-title'>🩻 {nombre_disp} &nbsp; {badge_d}</div>
                      <div class='card-row'>📋 RS: <span>{rs_d}</span> &nbsp;|&nbsp; Vence: <span>{vence_d}</span></div>
                      <div class='card-row'>🏭 Titular: <span>{titular_d}</span></div>
                      <div class='card-row'>📂 Fuente: <span>{fuente}</span></div>
                    </div>""", unsafe_allow_html=True)

                st.markdown(f"[🔗 Ver en portal oficial INVIMA ↗]({url_p})")

            if len(ok) > 10:
                st.info(f"Mostrando 10 de {len(ok)} resultados. Descarga la tabla completa abajo.")

            # Tabla completa
            with st.expander(f"📋 Ver tabla completa ({len(ok)} filas)"):
                df_ok = pd.DataFrame(ok).drop(columns=["_fuente", "_tipo", "_url_portal"], errors="ignore")
                st.dataframe(df_ok, width="stretch", hide_index=True)
                csv_exp = df_ok.to_csv(index=False).encode("utf-8-sig")
                st.download_button("⬇️ Exportar CSV", csv_exp, "resultados_invima.csv", "text/csv")

    # ── Resultado del maestro HAM ─────────────────────────────────────────
    cum_sidebar = None
    if modo == "🔬 Por CUM (expediente)":
        try:
            cum_sidebar = locals().get("cum_input", "")
        except Exception:
            pass
    if cum_sidebar and B is not None and B.medicamentos.get(cum_sidebar.strip().upper()):
        with st.expander("📗 Dato de tu maestro de medicamentos HAM"):
            st.json(B.medicamentos[cum_sidebar.strip().upper()])

# ================================ CHAT IA ================================
with t_chat:
    ui.section_header("ia", "Agente de parametrización",
                      "Asistente IA entrenado para resolver códigos dudosos usando únicamente tu base oficial.")
    agentes_info = ia.estado_agentes()
    ui.render_agente_cards(agentes_info, proveedor)

    if not proveedor:
        st.warning("Configura `OPENROUTER_API_KEY` o `NVIDIA_API_KEY` en el archivo `.env` para activar un agente.")
    else:
        c_ag, c_mod, c_clr = st.columns([1.4, 2.2, 0.9])
        def _sync_prov_tab():
            ss.ia_proveedor = ss.ia_proveedor_tab
        c_ag.selectbox("Agente activo", provs, index=provs.index(proveedor),
                       key="ia_proveedor_tab", on_change=_sync_prov_tab)
        mod_def = config.NVIDIA_MODEL if proveedor == "NVIDIA NIM" else config.OPENROUTER_MODEL
        modelo_activo = c_mod.text_input("Modelo", value=mod_def, key=f"modelo_tab_{proveedor}")
        c_clr.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
        if c_clr.button("🧹 Limpiar chat", width="stretch"):
            ss.chat = []
            st.rerun()

        hist = ss.setdefault("chat", [])
        if ss.get("contexto_ia"):
            st.caption("✓ Contexto del análisis actual cargado para responder sobre tu anexo / cruce HAM.")
        else:
            st.caption("Tip: procesa un anexo en ⚙️ Parametrizar para que el agente conozca tu cruce actual.")

        q1, q2, q3 = st.columns(3)
        pregunta_rapida = None
        if q1.button("📋 ¿Cómo interpreto el cruce HAM?", width="stretch"):
            pregunta_rapida = "Explícame de forma sencilla qué significan OK, PARAMETRIZAR, ACTUALIZAR TARIFA y ELIMINAR en el cruce HAM."
        if q2.button("🔍 ¿Qué hago con códigos eliminados?", width="stretch"):
            pregunta_rapida = "¿Cómo debo revisar un código que aparece eliminado o desagregado en la CUPS 2026?"
        if q3.button("🩺 Resumir mi análisis actual", width="stretch"):
            pregunta_rapida = "Resume los hallazgos principales del análisis actual y qué debería revisar primero."

        if hist:
            with st.container(height=360):
                for msg in hist:
                    with st.chat_message(msg["role"]):
                        st.markdown(msg["content"])
        else:
            st.info(f"Agente **{proveedor}** (`{modelo_activo}`) listo. Escribe una pregunta o usa los botones rápidos.")

        with st.form("form_chat_ia", clear_on_submit=True):
            fc1, fc2 = st.columns([5, 1])
            pregunta_txt = fc1.text_input("Pregunta", placeholder="Pregunta sobre el anexo, el cruce HAM o un código CUPS…",
                                         label_visibility="collapsed")
            enviar = fc2.form_submit_button("Enviar", type="primary", width="stretch")

        pregunta = pregunta_rapida or (pregunta_txt.strip() if enviar and pregunta_txt.strip() else None)
        if pregunta:
            hist.append({"role": "user", "content": pregunta})
            with st.spinner(f"Consultando a {proveedor} ({modelo_activo})…"):
                try:
                    resp = ia.chatear(proveedor, hist, ss.get("contexto_ia", ""), modelo=modelo_activo)
                except Exception as e:  # noqa: BLE001
                    resp = f"Error con la IA: {e}"
            hist.append({"role": "assistant", "content": resp})
            st.rerun()

# ================================ HISTORIAL ================================
with t_hist:
    ui.section_header("historial", "Historial de actividad",
                      "Registro local de anexos procesados y acciones realizadas por el equipo.")
    regs = H.cargar(300)
    if not regs:
        st.info("Aun no hay historial. Se guarda al procesar anexos y otras acciones.")
    else:
        dfh = pd.DataFrame(regs)
        hm1, hm2, hm3 = st.columns(3)
        hm1.metric("Acciones registradas", len(dfh))
        hm2.metric("Usuarios activos", int(dfh["usuario"].nunique()) if "usuario" in dfh.columns else 0)
        hm3.metric("Último registro", str(dfh["fecha"].iloc[0])[:16] if "fecha" in dfh.columns and len(dfh) else "—")
        c1, c2, c3 = st.columns([2,1,1])
        usuario_f = c1.text_input("Filtrar por usuario", "")
        accion_f = c2.text_input("Filtrar por accion", "")
        if usuario_f:
            dfh = dfh[dfh["usuario"].astype(str).str.contains(usuario_f, case=False, na=False)]
        if accion_f:
            dfh = dfh[dfh["accion"].astype(str).str.contains(accion_f, case=False, na=False)]
        st.dataframe(dfh, width="stretch", hide_index=True)
        st.download_button("Descargar historial (TXT)", dfh.to_csv(index=False, sep="\t").encode("utf-8-sig"),
                           file_name="historial_parametrizador.txt", mime="text/plain")
        st.download_button("Descargar historial (CSV)", dfh.to_csv(index=False).encode("utf-8-sig"),
                           file_name="historial_parametrizador.csv", mime="text/csv")

# ================================ DIAGNÓSTICO ================================
with t_diag:
    ui.section_header("diagnostico", "Diagnóstico y auto-reparación",
                      "Registro de errores, avisos de lectura y reparaciones automáticas de la app.")
    registros = D.cargar(200)
    errores = sum(1 for r in registros if r.get("nivel") == "ERROR")
    reparados = sum(1 for r in registros if r.get("estado") == "REPARADO")
    c_m1, c_m2, c_m3, c_m4 = st.columns(4)
    c_m1.metric("Eventos registrados", len(registros))
    c_m2.metric("Errores", errores)
    c_m3.metric("Reparaciones", reparados)
    c_m4.metric("Capacidad máxima", f"{config.CAPACIDAD_MAX_TECNOLOGIAS:,}".replace(",", "."))
    c_acc1, c_acc2, c_acc3 = st.columns([1.4, 1, 1])
    if c_acc1.button("🔧 Reparar automáticamente", type="primary", width="stretch"):
        with st.spinner("Verificando directorios, caché y archivos temporales…"):
            acciones = D.auto_reparar()
            D.registrar("Auto-reparación", None, nivel="AVISO",
                        contexto={"acciones": acciones}, reparacion="Comprobaciones finalizadas")
            ss.diag_acciones = acciones
        st.rerun()
    if c_acc2.button("🧹 Limpiar registro", width="stretch"):
        D.limpiar()
        ss.diag_acciones = None
        st.rerun()
    if registros:
        c_acc3.download_button("⬇️ Descargar informe", D.informe_texto().encode("utf-8-sig"),
                               file_name="diagnostico_parametrizador.txt", mime="text/plain", width="stretch")
    if ss.get("diag_acciones"):
        st.dataframe(pd.DataFrame(ss.diag_acciones), width="stretch", hide_index=True)
    if not registros:
        st.info("Sin errores ni avisos registrados. Todo está funcionando correctamente ✅")
    else:
        vista_diag = pd.DataFrame([{k: r.get(k, "") for k in
                                    ("fecha", "nivel", "origen", "mensaje", "estado", "reparacion")}
                                   for r in registros])
        st.dataframe(vista_diag, width="stretch", hide_index=True, height=420)
        with st.expander("Ver trazas completas"):
            for r in registros[:10]:
                st.markdown(f"**[{r.get('fecha')}] {r.get('nivel')} · {r.get('origen')}** — {r.get('mensaje')}")
                if r.get("contexto"):
                    st.caption(f"Contexto: {r['contexto']}")
                if r.get("reparacion"):
                    st.caption(f"Reparación: {r['reparacion']}")
                if r.get("traza"):
                    st.code(r["traza"], language="python")
