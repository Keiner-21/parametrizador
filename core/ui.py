"""Componentes visuales, tema, logos SVG y figuras para la interfaz Streamlit."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

# Paleta corporativa de salud & analítica
PALETTE = {
    "navy": "#0B2545",
    "primary": "#0F4C81",
    "teal": "#0D9488",
    "teal_light": "#14B8A6",
    "sky": "#0284C7",
    "emerald": "#059669",
    "amber": "#D97706",
    "rose": "#DC2626",
    "indigo": "#4F46E5",
    "slate": "#64748B",
}

LOGO_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" fill="none" style="width:100%;height:100%;display:block;">
  <defs>
    <linearGradient id="pmBg" x1="10" y1="8" x2="110" y2="112" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#0B2545"/>
      <stop offset="55%" stop-color="#0F4C81"/>
      <stop offset="100%" stop-color="#0D9488"/>
    </linearGradient>
    <linearGradient id="pmAcc" x1="28" y1="28" x2="92" y2="92" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#5EEAD4"/>
      <stop offset="100%" stop-color="#38BDF8"/>
    </linearGradient>
  </defs>
  <rect x="6" y="6" width="108" height="108" rx="26" fill="url(#pmBg)"/>
  <rect x="10" y="10" width="100" height="100" rx="22" stroke="rgba(255,255,255,0.22)" stroke-width="1.5"/>
  <path d="M60 22L88 33V57C88 75.5 75.8 90.8 60 97C44.2 90.8 32 75.5 32 57V33L60 22Z"
        fill="rgba(255,255,255,0.08)" stroke="url(#pmAcc)" stroke-width="2.6" stroke-linejoin="round"/>
  <rect x="55.5" y="34" width="9" height="27" rx="3" fill="#FFFFFF"/>
  <rect x="46.5" y="43" width="27" height="9" rx="3" fill="#FFFFFF"/>
  <path d="M41 72H49L54 64L60 79L66 67L71 72H79" stroke="#5EEAD4" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""

_ICONS = {
    "parametrizar": '<path d="M12 3v3m0 12v3M3 12h3m12 0h3M5.6 5.6l2.1 2.1m8.6 8.6l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/><circle cx="12" cy="12" r="4" stroke="currentColor" stroke-width="1.9"/>',
    "contratos": '<path d="M7 3h7l5 5v13a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"/><path d="M14 3v5h5M9 13h6M9 17h4" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/>',
    "bases": '<ellipse cx="12" cy="6" rx="7" ry="3" stroke="currentColor" stroke-width="1.9"/><path d="M5 6v6c0 1.66 3.13 3 7 3s7-1.34 7-3V6M5 12v6c0 1.66 3.13 3 7 3s7-1.34 7-3v-6" stroke="currentColor" stroke-width="1.9"/>',
    "glosas": '<path d="M12 3L2.5 19.5h19L12 3z" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"/><path d="M12 9.5v4.5M12 17h.01" stroke="currentColor" stroke-width="2.1" stroke-linecap="round"/>',
    "buscador": '<circle cx="11" cy="11" r="6.5" stroke="currentColor" stroke-width="1.9"/><path d="M16 16l4.5 4.5" stroke="currentColor" stroke-width="2.1" stroke-linecap="round"/>',
    "invima": '<path d="M9.5 4.5l10 10a4.24 4.24 0 0 1-6 6l-10-10a4.24 4.24 0 0 1 6-6z" stroke="currentColor" stroke-width="1.9"/><path d="M9 15l6-6" stroke="currentColor" stroke-width="1.9"/>',
    "ia": '<rect x="4" y="6" width="16" height="12" rx="3" stroke="currentColor" stroke-width="1.9"/><path d="M9 12h.01M15 12h.01M9.5 15.5h5M12 3v3" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
    "historial": '<circle cx="12" cy="12" r="8.5" stroke="currentColor" stroke-width="1.9"/><path d="M12 7.5V12l3 2" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/>',
}


def inyectar_estilos():
    """Aplica el sistema visual corporativo (paleta, tarjetas, botones, tablas y tabs)."""
    st.markdown("""
    <style>
    /* ── Tipografía y fondo ────────────────────────────────── */
    html, body, [class*="css"] {
        font-family: "Segoe UI", "Inter", system-ui, -apple-system, sans-serif;
    }
    [data-testid="stAppViewContainer"] {
        background: radial-gradient(circle at top right, #EBF4FA 0%, #F4F7FB 45%, #F8FAFC 100%);
    }
    .block-container {
        padding-top: 1.35rem !important;
        padding-bottom: 2.5rem !important;
    }

    /* ── Sidebar ejecutiva ─────────────────────────────────── */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #091D36 0%, #0F2D52 55%, #0D3D56 100%);
        border-right: 1px solid rgba(255,255,255,0.08);
    }
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {
        color: #E2E8F0 !important;
    }
    [data-testid="stSidebar"] [data-testid="stTextInputRootElement"],
    [data-testid="stSidebar"] [data-testid="stTextInputRootElement"] > div,
    [data-testid="stSidebar"] [data-baseweb="input"],
    [data-testid="stSidebar"] [data-baseweb="base-input"] {
        background: #13355B !important;
        background-color: #13355B !important;
        border-color: rgba(148,163,184,0.42) !important;
        border-radius: 9px !important;
    }
    [data-testid="stSidebar"] [data-baseweb="input"] input,
    [data-testid="stSidebar"] .stTextInput input {
        background: transparent !important;
        background-color: transparent !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        caret-color: #5EEAD4 !important;
    }
    [data-testid="stSidebar"] .stTextInput input::placeholder {
        color: #94A3B8 !important;
        -webkit-text-fill-color: #94A3B8 !important;
        opacity: 1 !important;
    }
    [data-testid="stSidebar"] [data-baseweb="select"] > div {
        background: #13355B !important;
        background-color: #13355B !important;
        border: 1px solid rgba(148,163,184,0.42) !important;
        border-radius: 9px !important;
        color: #FFFFFF !important;
    }
    [data-testid="stSidebar"] [data-baseweb="select"] * {
        color: #FFFFFF !important;
    }
    [data-testid="stSidebar"] [data-baseweb="select"] svg {
        fill: #FFFFFF !important;
    }
    [data-testid="stSidebar"] hr { border-color: rgba(148,163,184,0.2) !important; }

    /* ── Banner superior (Hero) ────────────────────────────── */
    .hero-wrap {
        background: linear-gradient(135deg, #0B2545 0%, #0F4C81 58%, #0D9488 100%);
        border-radius: 16px;
        padding: 18px 24px;
        margin-bottom: 16px;
        color: #FFFFFF;
        box-shadow: 0 10px 26px rgba(11, 37, 69, 0.16);
        border: 1px solid rgba(255,255,255,0.14);
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 16px;
    }
    .hero-brand { display: flex; align-items: center; gap: 16px; }
    .hero-logo {
        width: 56px; height: 56px; flex-shrink: 0;
        filter: drop-shadow(0 4px 10px rgba(0,0,0,0.22));
    }
    .hero-title {
        font-size: 1.42rem; font-weight: 800; letter-spacing: -0.02em;
        color: #FFFFFF; line-height: 1.15; margin: 0;
    }
    .hero-sub {
        font-size: 0.84rem; color: #CBD5E1; margin-top: 4px; font-weight: 500;
    }
    .hero-flow {
        display: flex; align-items: center; gap: 7px; flex-wrap: wrap;
    }
    .flow-pill {
        background: rgba(255,255,255,0.12);
        border: 1px solid rgba(255,255,255,0.20);
        padding: 5px 11px; border-radius: 999px;
        font-size: 0.76rem; font-weight: 600; color: #F8FAFC;
        backdrop-filter: blur(4px);
    }
    .flow-arrow { color: #5EEAD4; font-weight: 800; font-size: 0.85rem; }

    /* ── Encabezados de sección ────────────────────────────── */
    .sec-head {
        display: flex; align-items: center; gap: 12px;
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 4px solid #0D9488;
        border-radius: 12px;
        padding: 12px 16px;
        margin: 4px 0 14px 0;
        box-shadow: 0 2px 8px rgba(15, 41, 74, 0.04);
    }
    .sec-icon {
        width: 38px; height: 38px; border-radius: 10px;
        background: linear-gradient(135deg, #EFF6FF, #CCFBF1);
        color: #0F4C81;
        display: flex; align-items: center; justify-content: center;
        flex-shrink: 0;
        border: 1px solid #DBEAFE;
    }
    .sec-title { font-size: 1.1rem; font-weight: 700; color: #0B2545; margin: 0; line-height: 1.2; }
    .sec-sub   { font-size: 0.82rem; color: #475569; margin-top: 2px; }

    /* ── Pasos numerados ───────────────────────────────────── */
    .paso {
        display: flex; align-items: center; gap: 10px;
        background: linear-gradient(90deg, #0F2D52 0%, #0F4C81 65%, #0D9488 100%);
        color: #FFFFFF;
        padding: 9px 16px; border-radius: 11px;
        font-weight: 700; font-size: 0.93rem;
        margin: 18px 0 10px 0;
        box-shadow: 0 4px 12px rgba(15, 76, 129, 0.18);
    }
    .paso-dot {
        background: rgba(255,255,255,0.18);
        border: 1px solid rgba(255,255,255,0.32);
        color: #5EEAD4; font-weight: 800; font-size: 0.78rem;
        padding: 2px 8px; border-radius: 999px;
    }

    /* ── Métricas KPI ──────────────────────────────────────── */
    div[data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-top: 3px solid #0F4C81;
        border-radius: 13px;
        padding: 14px 16px;
        box-shadow: 0 2px 10px rgba(15, 41, 74, 0.05);
        transition: transform 0.15s ease, box-shadow 0.15s ease;
    }
    div[data-testid="stMetric"]:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 16px rgba(15, 41, 74, 0.09);
    }
    div[data-testid="stMetricLabel"] { color: #475569 !important; font-weight: 600 !important; }
    div[data-testid="stMetricValue"] {
        font-size: 1.75rem !important; font-weight: 800 !important; color: #0B2545 !important;
    }

    /* ── Tabs principales ──────────────────────────────────── */
    div[data-baseweb="tab-list"] {
        gap: 6px;
        background: #FFFFFF;
        padding: 6px 8px;
        border-radius: 13px;
        border: 1px solid #E2E8F0;
        box-shadow: 0 2px 8px rgba(15, 41, 74, 0.04);
    }
    button[data-baseweb="tab"] {
        font-weight: 600 !important;
        font-size: 0.86rem !important;
        border-radius: 9px !important;
        padding: 8px 13px !important;
        color: #475569 !important;
        border-bottom: none !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(135deg, #0F4C81, #0D9488) !important;
        color: #FFFFFF !important;
        box-shadow: 0 3px 10px rgba(13, 148, 136, 0.25);
    }
    div[data-baseweb="tab-highlight"] { display: none !important; }

    /* ── Botones y cargas ──────────────────────────────────── */
    button[kind="primary"] {
        background: linear-gradient(135deg, #0F4C81 0%, #0D9488 100%) !important;
        border: none !important;
        border-radius: 10px !important;
        font-weight: 700 !important;
        box-shadow: 0 4px 12px rgba(15, 76, 129, 0.22) !important;
    }
    button[kind="primary"]:hover { filter: brightness(1.06); }
    button[kind="secondary"] {
        border-radius: 10px !important;
        border-color: #CBD5E1 !important;
        font-weight: 600 !important;
    }
    [data-testid="stFileUploaderDropzone"] {
        background: #FFFFFF !important;
        border: 1.8px dashed #94A3B8 !important;
        border-radius: 12px !important;
    }
    [data-testid="stFileUploaderDropzone"]:hover {
        border-color: #0D9488 !important;
        background: #F0FDFA !important;
    }

    /* ── Tablas ────────────────────────────────────────────── */
    [data-testid="stDataFrame"] {
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        overflow: hidden;
        background: #FFFFFF;
    }
    [data-testid="stDataFrame"] th {
        background: #EFF4FA !important;
        color: #0B2545 !important;
        font-weight: 700 !important;
    }

    /* ── Badges y cards ────────────────────────────────────── */
    .badge-ok   {background:#D1FAE5;color:#065F46;padding:3px 11px;border-radius:999px;font-size:.78rem;font-weight:700;display:inline-block;}
    .badge-warn {background:#FEF3C7;color:#92400E;padding:3px 11px;border-radius:999px;font-size:.78rem;font-weight:700;display:inline-block;}
    .badge-err  {background:#FEE2E2;color:#991B1B;padding:3px 11px;border-radius:999px;font-size:.78rem;font-weight:700;display:inline-block;}
    .badge-info {background:#E0F2FE;color:#075985;padding:3px 11px;border-radius:999px;font-size:.78rem;font-weight:700;display:inline-block;}
    .card {
        background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 13px;
        padding: 16px 20px; margin-bottom: 12px;
        box-shadow: 0 2px 10px rgba(15, 41, 74, 0.05);
    }
    .card-title {font-weight:700; color:#0F4C81; font-size:1rem; margin-bottom:6px;}
    .card-row   {font-size:.88rem; color:#334155; margin:3px 0;}
    .card-row span {font-weight:600; color:#0F172A;}
    </style>
    """, unsafe_allow_html=True)


def render_sidebar_brand():
    """Logo y marca corporativa en la barra lateral."""
    st.markdown(f"""
    <div style="text-align:center;padding:12px 0 4px 0;">
      <div style="width:68px;height:68px;margin:0 auto 10px auto;">{LOGO_SVG}</div>
      <div style="font-size:1.25rem;font-weight:800;letter-spacing:.3px;color:#FFFFFF;">Parametrizador</div>
      <div style="font-size:.74rem;color:#94A3B8;margin-top:2px;">Gestión Tarifaria · EPS</div>
    </div>""", unsafe_allow_html=True)


def render_hero(bases_ok: bool, info_c: dict, proveedor: str | None):
    """Banner superior con logo, estado en vivo y flujo visual."""
    est_base = "Bases activas" if bases_ok else "Bases pendientes"
    est_ia = f"IA: {proveedor}" if proveedor else "IA sin clave"
    tot = info_c.get("total_registros", 0) if bases_ok else 0
    reg_txt = f" · {tot:,} reg.".replace(",", ".") if isinstance(tot, int) and tot else ""
    st.markdown(f"""
    <div class="hero-wrap">
      <div class="hero-brand">
        <div class="hero-logo">{LOGO_SVG}</div>
        <div>
          <div class="hero-title">Parametrizador Tarifario EPS</div>
          <div class="hero-sub">Homologación CUPS 2026 · Cruce HAM · Validación INVIMA · {est_base}{reg_txt} · {est_ia}</div>
        </div>
      </div>
      <div class="hero-flow">
        <span class="flow-pill">1. Anexo</span>
        <span class="flow-arrow">→</span>
        <span class="flow-pill">2. Códigos vigentes</span>
        <span class="flow-arrow">→</span>
        <span class="flow-pill">3. Cruce HAM</span>
        <span class="flow-arrow">→</span>
        <span class="flow-pill">4. 17.ANEX</span>
      </div>
    </div>""", unsafe_allow_html=True)


def section_header(icon_key: str, title: str, subtitle: str = ""):
    """Encabezado uniforme con ícono SVG vectorial para cada módulo."""
    svg_inner = _ICONS.get(icon_key, _ICONS["parametrizar"])
    svg = f'<svg width="21" height="21" viewBox="0 0 24 24" fill="none">{svg_inner}</svg>'
    sub_html = f'<div class="sec-sub">{subtitle}</div>' if subtitle else ""
    st.markdown(f"""
    <div class="sec-head">
      <div class="sec-icon">{svg}</div>
      <div>
        <div class="sec-title">{title}</div>
        {sub_html}
      </div>
    </div>""", unsafe_allow_html=True)


def paso(txt: str):
    """Barra visual de paso numerado."""
    partes = txt.split("·", 1)
    if len(partes) == 2:
        st.markdown(f'<div class="paso"><span class="paso-dot">{partes[0].strip()}</span><span>{partes[1].strip()}</span></div>',
                    unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="paso">{txt}</div>', unsafe_allow_html=True)


def _estilar_chart(chart: alt.Chart, height: int = 250) -> alt.Chart:
    return (chart.properties(height=height)
            .configure(background="transparent")
            .configure_view(strokeWidth=0)
            .configure_axis(labelColor="#334155", titleColor="#0B2545", gridColor="#E2E8F0",
                            labelFontSize=11, titleFontSize=12)
            .configure_legend(labelColor="#334155", titleColor="#0B2545", labelFontSize=11))


def render_figuras_bases(est_df: pd.DataFrame):
    """Figura de barras horizontales con el volumen de registros por base."""
    df = est_df.copy()
    df["FILAS"] = pd.to_numeric(df["FILAS"], errors="coerce").fillna(0).astype(int)
    if df["FILAS"].sum() == 0:
        return
    ch = alt.Chart(df).mark_bar(cornerRadiusEnd=6).encode(
        x=alt.X("FILAS:Q", title="Registros cargados"),
        y=alt.Y("BASE:N", sort="-x", title=None),
        color=alt.condition(
            alt.datum.CARGADA == "SÍ",
            alt.value(PALETTE["teal"]),
            alt.value("#CBD5E1"),
        ),
        tooltip=["BASE:N", "CARGADA:N", alt.Tooltip("FILAS:Q", format=",")],
    ).properties(title="Cobertura actual de las bases")
    st.altair_chart(_estilar_chart(ch, 230), width="stretch")


def render_figuras_contratos(ci_df: pd.DataFrame):
    """Figuras resumen de vigencia y otrosí de contratos consultados."""
    if ci_df is None or ci_df.empty:
        return
    enc = ci_df[ci_df["ENCONTRADO"] == "SÍ"]
    if enc.empty:
        return
    c1, c2 = st.columns(2)
    with c1:
        vig = enc["VIGENTE_HOY"].fillna("SIN DATO").value_counts().reset_index()
        vig.columns = ["VIGENCIA", "CANTIDAD"]
        ch1 = alt.Chart(vig).mark_arc(innerRadius=48, outerRadius=82).encode(
            theta=alt.Theta("CANTIDAD:Q"),
            color=alt.Color("VIGENCIA:N", scale=alt.Scale(
                domain=["SÍ", "NO", "SIN DATO"],
                range=[PALETTE["emerald"], PALETTE["rose"], PALETTE["slate"]],
            )),
            tooltip=["VIGENCIA:N", "CANTIDAD:Q"],
        ).properties(title="Vigencia de contratos encontrados")
        st.altair_chart(_estilar_chart(ch1, 220), width="stretch")
    with c2:
        ot = enc["TIENE_OTROSI"].fillna("NO").value_counts().reset_index()
        ot.columns = ["OTROSI", "CANTIDAD"]
        ch2 = alt.Chart(ot).mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=48).encode(
            x=alt.X("OTROSI:N", title="¿Tiene otrosí?"),
            y=alt.Y("CANTIDAD:Q", title="Contratos"),
            color=alt.Color("OTROSI:N", scale=alt.Scale(
                domain=["SÍ", "NO"],
                range=[PALETTE["amber"], PALETTE["primary"]],
            ), legend=None),
            tooltip=["OTROSI:N", "CANTIDAD:Q"],
        ).properties(title="Contratos con otrosí")
        st.altair_chart(_estilar_chart(ch2, 220), width="stretch")


def render_figuras_parametrizacion(analisis_df: pd.DataFrame, cmp_df: pd.DataFrame | None):
    """Panel gráfico con distribución por tipo de tecnología y resultado del cruce HAM."""
    if analisis_df is None or analisis_df.empty:
        return
    c1, c2 = st.columns(2)
    with c1:
        tipos = analisis_df["TIPO"].fillna("SIN TIPO").replace("", "SIN TIPO").value_counts().reset_index()
        tipos.columns = ["TIPO", "ITEMS"]
        ch1 = alt.Chart(tipos).mark_arc(innerRadius=50, outerRadius=86).encode(
            theta=alt.Theta("ITEMS:Q"),
            color=alt.Color("TIPO:N", scale=alt.Scale(
                range=[PALETTE["primary"], PALETTE["teal"], PALETTE["sky"],
                       PALETTE["indigo"], PALETTE["amber"], PALETTE["emerald"], PALETTE["slate"]]
            )),
            tooltip=["TIPO:N", "ITEMS:Q"],
        ).properties(title="Distribución por tipo de tecnología")
        st.altair_chart(_estilar_chart(ch1, 250), width="stretch")

    with c2:
        if cmp_df is not None and not cmp_df.empty:
            acc = cmp_df["ACCION"].value_counts().reset_index()
            acc.columns = ["ACCION", "CANTIDAD"]
            dom = ["OK", "PARAMETRIZAR", "ACTUALIZAR TARIFA", "ELIMINAR", "REVISAR", "USAR CÓDIGO HAM"]
            rng = [PALETTE["emerald"], PALETTE["sky"], PALETTE["amber"], PALETTE["rose"], PALETTE["indigo"], PALETTE["teal"]]
            ch2 = alt.Chart(acc).mark_bar(cornerRadiusEnd=6).encode(
                x=alt.X("CANTIDAD:Q", title="Registros en cruce"),
                y=alt.Y("ACCION:N", sort="-x", title=None),
                color=alt.Color("ACCION:N", scale=alt.Scale(domain=dom, range=rng), legend=None),
                tooltip=["ACCION:N", "CANTIDAD:Q"],
            ).properties(title="Resultado del cruce contra HAM")
        else:
            est = analisis_df["ESTADO_CODIGO"].fillna("SIN ESTADO").value_counts().reset_index()
            est.columns = ["ESTADO", "ITEMS"]
            ch2 = alt.Chart(est).mark_bar(cornerRadiusEnd=6).encode(
                x=alt.X("ITEMS:Q", title="Ítems"),
                y=alt.Y("ESTADO:N", sort="-x", title=None),
                color=alt.value(PALETTE["primary"]),
                tooltip=["ESTADO:N", "ITEMS:Q"],
            ).properties(title="Estado de códigos homologados")
        st.altair_chart(_estilar_chart(ch2, 250), width="stretch")


def render_agente_cards(agentes: list[dict], activo: str | None):
    """Muestra tarjetas visuales con el estado y modelo de cada agente IA."""
    cols = st.columns(max(len(agentes), 1))
    for col, ag in zip(cols, agentes):
        es_activo = ag["nombre"] == activo
        borde = "#0D9488" if es_activo else "#E2E8F0"
        bg = "linear-gradient(135deg,#F0FDFA,#FFFFFF)" if es_activo else "#FFFFFF"
        if ag["activo"]:
            badge = "<span class='badge-ok'>✓ Activo</span>" if es_activo else "<span class='badge-info'>Disponible</span>"
        else:
            badge = "<span class='badge-warn'>Sin clave en .env</span>"
        col.markdown(
            f"""<div class="card" style="border:1.5px solid {borde};background:{bg};margin-bottom:8px;">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                    <span class="card-title" style="margin:0;">🤖 {ag['nombre']}</span>
                    {badge}
                </div>
                <div class="card-row"><span>Modelo:</span> <code>{ag['modelo']}</code></div>
                <div style="font-size:.8rem;color:#64748B;margin-top:4px;">{ag['descripcion']}</div>
            </div>""",
            unsafe_allow_html=True,
        )


def render_figuras_glosas(por_causa: pd.DataFrame):
    """Figura horizontal con el valor glosado por causa y responsable."""
    if por_causa is None or por_causa.empty:
        return
    df = por_causa.copy()
    df["VALOR_GLOSADO"] = pd.to_numeric(df["VALOR_GLOSADO"], errors="coerce").fillna(0)
    ch = alt.Chart(df).mark_bar(cornerRadiusEnd=6).encode(
        x=alt.X("VALOR_GLOSADO:Q", title="Valor glosado ($)"),
        y=alt.Y("CAUSA:N", sort="-x", title=None),
        color=alt.Color("RESPONSABLE:N", scale=alt.Scale(
            range=[PALETTE["rose"], PALETTE["amber"], PALETTE["primary"], PALETTE["teal"]]
        )),
        tooltip=["CAUSA:N", "RESPONSABLE:N", "GLOSAS:Q", alt.Tooltip("VALOR_GLOSADO:Q", format=",.0f")],
    ).properties(title="Valor glosado por causa y responsable")
    st.altair_chart(_estilar_chart(ch, 260), width="stretch")
