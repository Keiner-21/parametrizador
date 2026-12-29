"""Sistema visual minimalista y componentes gráficos para Streamlit."""
from __future__ import annotations

import base64
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
_SIDEBAR_BG_PATH = _ASSETS_DIR / "sidebar_bg.jpg"
_SIDEBAR_BG_B64 = (
    base64.b64encode(_SIDEBAR_BG_PATH.read_bytes()).decode("ascii")
    if _SIDEBAR_BG_PATH.exists()
    else ""
)

PALETTE = {
    "ink": "#0F172A",
    "slate": "#475569",
    "muted": "#94A3B8",
    "primary": "#1E3A5F",
    "teal": "#0D9488",
    "sky": "#0284C7",
    "emerald": "#059669",
    "amber": "#D97706",
    "rose": "#DC2626",
}

LOGO_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none" style="width:100%;height:100%;display:block;">
  <rect x="4" y="4" width="56" height="56" rx="14" fill="#0F172A"/>
  <rect x="5" y="5" width="54" height="54" rx="13" stroke="rgba(255,255,255,0.12)" stroke-width="1"/>
  <rect x="29" y="16" width="6" height="20" rx="2" fill="#FFFFFF"/>
  <rect x="22" y="23" width="20" height="6" rx="2" fill="#FFFFFF"/>
  <path d="M17 44H24L28 38L33 48L37.5 41L40.5 44H47" stroke="#14B8A6" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""

_ICONS = {
    "parametrizar": '<path d="M12 3v3m0 12v3M3 12h3m12 0h3M5.6 5.6l2.1 2.1m8.6 8.6l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1" stroke="currentColor" stroke-width="1.75" stroke-linecap="round"/><circle cx="12" cy="12" r="3.8" stroke="currentColor" stroke-width="1.75"/>',
    "contratos": '<path d="M7 3h7l5 5v13a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round"/><path d="M14 3v5h5M9 13h6M9 17h4" stroke="currentColor" stroke-width="1.75" stroke-linecap="round"/>',
    "bases": '<ellipse cx="12" cy="6" rx="7" ry="3" stroke="currentColor" stroke-width="1.75"/><path d="M5 6v6c0 1.66 3.13 3 7 3s7-1.34 7-3V6M5 12v6c0 1.66 3.13 3 7 3s7-1.34 7-3v-6" stroke="currentColor" stroke-width="1.75"/>',
    "glosas": '<path d="M12 3.5L3 19.5h18L12 3.5z" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round"/><path d="M12 9.5v4.5M12 17h.01" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/>',
    "buscador": '<circle cx="11" cy="11" r="6.5" stroke="currentColor" stroke-width="1.75"/><path d="M16 16l4.5 4.5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/>',
    "invima": '<path d="M9.5 4.5l10 10a4.24 4.24 0 0 1-6 6l-10-10a4.24 4.24 0 0 1 6-6z" stroke="currentColor" stroke-width="1.75"/><path d="M9 15l6-6" stroke="currentColor" stroke-width="1.75"/>',
    "ia": '<rect x="4" y="6" width="16" height="12" rx="3" stroke="currentColor" stroke-width="1.75"/><path d="M9 12h.01M15 12h.01M9.5 15.5h5M12 3v3" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
    "historial": '<circle cx="12" cy="12" r="8.5" stroke="currentColor" stroke-width="1.75"/><path d="M12 7.5V12l3 2" stroke="currentColor" stroke-width="1.75" stroke-linecap="round"/>',
    "modificados": '<path d="M4 7h16M4 12h10M4 17h7" stroke="currentColor" stroke-width="1.75" stroke-linecap="round"/><path d="M16 14l2 2 4-4" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>',
    "diagnostico": '<path d="M3 12h4l3-7 4 14 3-7h4" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>',
}


def inyectar_estilos(fullscreen: bool = False):
    """Aplica el sistema visual minimalista corporativo."""
    fs_css = ""
    if fullscreen:
        fs_css = """
        [data-testid="stSidebar"] { display: none !important; }
        [data-testid="stSidebarCollapsedControl"] { display: none !important; }
        .block-container {
            max-width: 100% !important;
            padding: 1rem 2rem 2rem 2rem !important;
        }
        """
    else:
        fs_css = """
        .block-container {
            max-width: 1320px;
            padding-top: 1.25rem !important;
            padding-bottom: 2.5rem !important;
        }
        """

    sidebar_bg_css = (
        f"""
        background-color: #0F172A !important;
        background-image:
            linear-gradient(180deg, rgba(11, 23, 42, 0.72) 0%, rgba(15, 23, 42, 0.42) 48%, rgba(11, 23, 42, 0.84) 100%),
            url("data:image/jpeg;base64,{_SIDEBAR_BG_B64}") !important;
        background-size: cover !important;
        background-position: center 30% !important;
        background-repeat: no-repeat !important;
        """
        if _SIDEBAR_BG_B64
        else "background: linear-gradient(180deg, #0F172A 0%, #132238 100%);"
    )

    st.markdown(f"""
    <style>
    /* ── Tipografía y lienzo agradable ─────────────────────── */
    html, body, [class*="css"] {{
        font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
    }}
    [data-testid="stAppViewContainer"] {{
        background: linear-gradient(180deg, #F4F7FB 0%, #F8FAFC 100%);
    }}
    {fs_css}

    /* ── Sidebar oscura con imagen médica de fondo ─────────── */
    [data-testid="stSidebar"] {{
        {sidebar_bg_css}
        border-right: 1px solid #1E293B;
    }}
    [data-testid="stSidebar"] > div:first-child {{
        background: transparent !important;
    }}
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {{
        color: #F8FAFC !important;
        font-size: 0.82rem !important;
        font-weight: 500 !important;
        text-shadow: 0 1px 4px rgba(2, 6, 23, 0.85);
    }}
    [data-testid="stSidebar"] [data-testid="stTextInputRootElement"],
    [data-testid="stSidebar"] [data-testid="stTextInputRootElement"] > div,
    [data-testid="stSidebar"] [data-baseweb="input"],
    [data-testid="stSidebar"] [data-baseweb="base-input"] {{
        background: rgba(15, 23, 42, 0.82) !important;
        background-color: rgba(15, 23, 42, 0.82) !important;
        backdrop-filter: blur(6px);
        border: 1px solid rgba(148, 163, 184, 0.38) !important;
        border-radius: 9px !important;
        box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.25) !important;
    }}
    [data-testid="stSidebar"] [data-baseweb="input"] input,
    [data-testid="stSidebar"] .stTextInput input {{
        background: transparent !important;
        color: #F8FAFC !important;
        -webkit-text-fill-color: #F8FAFC !important;
        caret-color: #14B8A6 !important;
    }}
    [data-testid="stSidebar"] .stTextInput input::placeholder {{
        color: #94A3B8 !important;
        -webkit-text-fill-color: #94A3B8 !important;
        opacity: 1 !important;
    }}
    [data-testid="stSidebar"] [data-baseweb="select"] > div {{
        background: rgba(15, 23, 42, 0.82) !important;
        background-color: rgba(15, 23, 42, 0.82) !important;
        backdrop-filter: blur(6px);
        border: 1px solid rgba(148, 163, 184, 0.38) !important;
        border-radius: 9px !important;
        color: #F8FAFC !important;
        box-shadow: 0 2px 0 rgba(2, 6, 23, 0.6) !important;
    }}
    [data-testid="stSidebar"] [data-baseweb="select"] * {{ color: #F8FAFC !important; }}
    [data-testid="stSidebar"] [data-baseweb="select"] svg {{ fill: #94A3B8 !important; }}
    [data-testid="stSidebar"] hr {{ border-color: #1E293B !important; margin: 0.85rem 0 !important; }}

    /* ── Barra superior limpia ─────────────────────────────── */
    .topbar {{
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 14px;
        padding: 14px 20px;
        margin-bottom: 14px;
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 14px;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04), inset 0 1px 0 #FFFFFF;
    }}
    .topbar-brand {{ display: flex; align-items: center; gap: 13px; }}
    .topbar-logo {{ width: 40px; height: 40px; flex-shrink: 0; }}
    .topbar-title {{
        font-size: 1.12rem; font-weight: 700; letter-spacing: -0.02em;
        color: #0F172A; line-height: 1.2;
    }}
    .topbar-sub {{
        font-size: 0.8rem; color: #64748B; margin-top: 2px;
    }}
    .topbar-right {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
    .pill-muted {{
        background: #F1F5F9; color: #475569; border: 1px solid #E2E8F0;
        padding: 4px 11px; border-radius: 999px; font-size: 0.74rem; font-weight: 600;
    }}
    .pill-ok {{
        background: #ECFDF5; color: #065F46; border: 1px solid #A7F3D0;
        padding: 4px 11px; border-radius: 999px; font-size: 0.74rem; font-weight: 600;
    }}
    .pill-warn {{
        background: #FFFBEB; color: #92400E; border: 1px solid #FDE68A;
        padding: 4px 11px; border-radius: 999px; font-size: 0.74rem; font-weight: 600;
    }}

    /* ── Encabezados de sección ────────────────────────────── */
    .sec-head {{
        display: flex; align-items: center; gap: 12px;
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 12px 16px;
        margin: 4px 0 14px 0;
        box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
    }}
    .sec-icon {{
        width: 36px; height: 36px; border-radius: 10px;
        background: #F0FDFA;
        color: #0F766E;
        display: flex; align-items: center; justify-content: center;
        flex-shrink: 0;
        border: 1px solid #CCFBF1;
        box-shadow: 0 1px 2px rgba(13, 148, 136, 0.08);
    }}
    .sec-title {{ font-size: 1.06rem; font-weight: 700; color: #0F172A; letter-spacing: -0.01em; line-height: 1.2; }}
    .sec-sub   {{ font-size: 0.81rem; color: #64748B; margin-top: 2px; }}

    /* ── Pasos en tarjeta clara y entendible ───────────────── */
    .paso {{
        display: flex; align-items: center; gap: 11px;
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 4px solid #0D9488;
        border-radius: 10px;
        padding: 9px 14px;
        margin: 16px 0 10px 0;
        color: #0F172A; font-weight: 600; font-size: 0.91rem;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
    }}
    .paso-dot {{
        background: linear-gradient(180deg, #0F4C81 0%, #0B3B66 100%);
        color: #FFFFFF;
        font-weight: 700; font-size: 0.72rem; letter-spacing: 0.03em;
        padding: 3px 9px; border-radius: 7px;
        box-shadow: 0 1px 0 #072847;
    }}

    /* ── Barra de vista en pantalla completa ───────────────── */
    .fs-bar {{
        background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 12px;
        padding: 12px 18px; margin-bottom: 12px;
        display: flex; align-items: center; justify-content: space-between;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
    }}
    .fs-title {{ font-size: 1.08rem; font-weight: 700; color: #0F172A; }}
    .fs-sub   {{ font-size: 0.8rem; color: #64748B; margin-top: 2px; }}

    /* ── Métricas KPI ──────────────────────────────────────── */
    div[data-testid="stMetric"] {{
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-top: 3px solid #0D9488;
        border-radius: 12px;
        padding: 12px 14px;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
        transition: transform 0.14s ease, box-shadow 0.14s ease;
    }}
    div[data-testid="stMetric"]:hover {{
        transform: translateY(-1px);
        box-shadow: 0 5px 14px rgba(15, 23, 42, 0.07);
    }}
    div[data-testid="stMetricLabel"] {{
        color: #64748B !important; font-weight: 600 !important; font-size: 0.78rem !important;
    }}
    div[data-testid="stMetricValue"] {{
        font-size: 1.58rem !important; font-weight: 700 !important;
        color: #0F172A !important; font-variant-numeric: tabular-nums;
    }}

    /* ── Tabs minimalistas en realce suave ─────────────────── */
    div[data-baseweb="tab-list"] {{
        gap: 5px;
        background: #EAF0F6;
        padding: 5px;
        border-radius: 12px;
        border: 1px solid #DDE5EE;
        margin-bottom: 12px;
    }}
    button[data-baseweb="tab"] {{
        font-weight: 500 !important;
        font-size: 0.84rem !important;
        padding: 7px 14px !important;
        color: #475569 !important;
        border-radius: 9px !important;
        background: transparent !important;
        transition: all 0.14s ease !important;
    }}
    button[data-baseweb="tab"]:hover {{
        color: #0F172A !important;
        background: rgba(255, 255, 255, 0.65) !important;
    }}
    button[data-baseweb="tab"][aria-selected="true"] {{
        color: #0F172A !important;
        font-weight: 700 !important;
        background: #FFFFFF !important;
        box-shadow: 0 2px 0 #CBD5E1, 0 3px 8px rgba(15, 23, 42, 0.07), inset 0 -2px 0 #0D9488 !important;
    }}
    div[data-baseweb="tab-highlight"] {{ display: none !important; }}

    /* ── Botones minimalistas en realce táctil ─────────────── */
    [data-testid="stButton"] button,
    [data-testid="stDownloadButton"] button,
    [data-testid="stFormSubmitButton"] button {{
        border-radius: 10px !important;
        min-height: 40px !important;
        padding: 0.45rem 1rem !important;
        transition: transform 0.12s ease, box-shadow 0.12s ease, background 0.15s ease, border-color 0.15s ease !important;
    }}
    button[kind="primary"] {{
        background: linear-gradient(180deg, #165B8C 0%, #0F4369 100%) !important;
        color: #FFFFFF !important;
        border: 1px solid #0C3654 !important;
        font-weight: 600 !important;
        font-size: 0.86rem !important;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.22), 0 3px 0 #08273E, 0 5px 12px rgba(15, 67, 105, 0.20) !important;
    }}
    button[kind="primary"]:hover {{
        background: linear-gradient(180deg, #1B689E 0%, #124E79 100%) !important;
        transform: translateY(-1px) !important;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.26), 0 4px 0 #08273E, 0 8px 16px rgba(15, 67, 105, 0.25) !important;
    }}
    button[kind="primary"]:active {{
        transform: translateY(2px) !important;
        box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.2), 0 1px 0 #08273E !important;
    }}
    button[kind="secondary"] {{
        background: linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%) !important;
        color: #0F172A !important;
        border: 1px solid #CBD5E1 !important;
        font-weight: 600 !important;
        font-size: 0.85rem !important;
        box-shadow: inset 0 1px 0 #FFFFFF, 0 2px 0 #CBD5E1, 0 3px 8px rgba(15, 23, 42, 0.06) !important;
    }}
    button[kind="secondary"]:hover {{
        background: linear-gradient(180deg, #FFFFFF 0%, #F0FDFA 100%) !important;
        border-color: #0D9488 !important;
        color: #0F172A !important;
        transform: translateY(-1px) !important;
        box-shadow: inset 0 1px 0 #FFFFFF, 0 3px 0 #99F6E4, 0 6px 14px rgba(13, 148, 136, 0.14) !important;
    }}
    button[kind="secondary"]:active {{
        transform: translateY(1px) !important;
        box-shadow: inset 0 1px 2px rgba(15, 23, 42, 0.08), 0 1px 0 #CBD5E1 !important;
    }}

    /* ── Cargas, inputs y expanders limpios ────────────────── */
    [data-testid="stFileUploaderDropzone"] {{
        background: #FFFFFF !important;
        border: 1.5px dashed #CBD5E1 !important;
        border-radius: 12px !important;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03) !important;
    }}
    [data-testid="stFileUploaderDropzone"]:hover {{
        border-color: #0D9488 !important;
        background: #F0FDFA !important;
    }}
    [data-testid="stExpander"] {{
        background: #FFFFFF !important;
        border: 1px solid #E2E8F0 !important;
        border-radius: 11px !important;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03) !important;
    }}

    /* ── Tablas ────────────────────────────────────────────── */
    [data-testid="stDataFrame"] {{
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        overflow: hidden;
        background: #FFFFFF;
        box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
    }}
    [data-testid="stDataFrame"] th {{
        background: #F1F5F9 !important;
        color: #1E293B !important;
        font-weight: 600 !important;
    }}

    /* ── Badges y cards ────────────────────────────────────── */
    .badge-ok   {{background:#ECFDF5;color:#065F46;padding:3px 10px;border-radius:999px;font-size:.74rem;font-weight:600;border:1px solid #A7F3D0;display:inline-block;}}
    .badge-warn {{background:#FFFBEB;color:#92400E;padding:3px 10px;border-radius:999px;font-size:.74rem;font-weight:600;border:1px solid #FDE68A;display:inline-block;}}
    .badge-err  {{background:#FEF2F2;color:#991B1B;padding:3px 10px;border-radius:999px;font-size:.74rem;font-weight:600;border:1px solid #FECACA;display:inline-block;}}
    .badge-info {{background:#F1F5F9;color:#334155;padding:3px 10px;border-radius:999px;font-size:.74rem;font-weight:600;border:1px solid #CBD5E1;display:inline-block;}}
    .card {{
        background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 12px;
        padding: 15px 18px; margin-bottom: 10px;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
    }}
    .card-title {{font-weight:600; color:#0F172A; font-size:0.95rem; margin-bottom:6px;}}
    .card-row   {{font-size:.84rem; color:#475569; margin:2px 0;}}
    .card-row span {{font-weight:600; color:#0F172A;}}
    </style>
    """, unsafe_allow_html=True)


def render_sidebar_brand():
    """Logo y marca minimalista en la barra lateral."""
    st.markdown(f"""
    <div style="display:flex;align-items:center;gap:11px;padding:6px 2px 2px 2px;">
      <div style="width:36px;height:36px;flex-shrink:0;">{LOGO_SVG}</div>
      <div>
        <div style="font-size:1rem;font-weight:700;letter-spacing:-0.01em;color:#F8FAFC;line-height:1.15;">Parametrizador</div>
        <div style="font-size:0.72rem;color:#94A3B8;">Gestión Tarifaria · EPS</div>
      </div>
    </div>""", unsafe_allow_html=True)


def render_hero(bases_ok: bool, info_c: dict, proveedor: str | None):
    """Barra superior minimalista con estado del sistema."""
    tot = info_c.get("total_registros", 0) if bases_ok else 0
    reg_txt = f" · {tot:,}".replace(",", ".") if isinstance(tot, int) and tot else ""
    base_pill = (f'<span class="pill-ok">Bases activas{reg_txt}</span>' if bases_ok
                 else '<span class="pill-warn">Bases pendientes</span>')
    ia_pill = (f'<span class="pill-ok">IA · {proveedor}</span>' if proveedor
               else '<span class="pill-muted">IA sin configurar</span>')
    st.markdown(f"""
    <div class="topbar">
      <div class="topbar-brand">
        <div class="topbar-logo">{LOGO_SVG}</div>
        <div>
          <div class="topbar-title">Parametrizador Tarifario</div>
          <div class="topbar-sub">Anexo tarifario → Homologación CUPS 2026 → Cruce HAM → 17.ANEX</div>
        </div>
      </div>
      <div class="topbar-right">
        {base_pill}
        {ia_pill}
      </div>
    </div>""", unsafe_allow_html=True)


def section_header(icon_key: str, title: str, subtitle: str = ""):
    """Encabezado minimalista con ícono SVG monocromático."""
    svg_inner = _ICONS.get(icon_key, _ICONS["parametrizar"])
    svg = f'<svg width="18" height="18" viewBox="0 0 24 24" fill="none">{svg_inner}</svg>'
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
    """Encabezado arquitectónico de paso."""
    partes = txt.split("·", 1)
    if len(partes) == 2:
        num = partes[0].strip().replace("Paso ", "0") if "Paso " in partes[0] else partes[0].strip()
        st.markdown(f'<div class="paso"><span class="paso-dot">{num}</span><span>{partes[1].strip()}</span></div>',
                    unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="paso">{txt}</div>', unsafe_allow_html=True)


def _estilar_chart(chart: alt.Chart, height: int = 235) -> alt.Chart:
    return (chart.properties(height=height)
            .configure(background="transparent")
            .configure_view(strokeWidth=0)
            .configure_title(color="#0F172A", fontSize=12, fontWeight=600, anchor="start")
            .configure_axis(labelColor="#475569", titleColor="#334155", gridColor="#E2E8F0",
                            domainColor="#CBD5E1", labelFontSize=11, titleFontSize=11)
            .configure_legend(labelColor="#475569", titleColor="#0F172A", labelFontSize=11))


def render_figuras_bases(est_df: pd.DataFrame):
    """Gráfico minimalista de cobertura por base."""
    df = est_df.copy()
    df["FILAS"] = pd.to_numeric(df["FILAS"], errors="coerce").fillna(0).astype(int)
    if df["FILAS"].sum() == 0:
        return
    ch = alt.Chart(df).mark_bar(cornerRadiusEnd=4, size=16).encode(
        x=alt.X("FILAS:Q", title="Registros"),
        y=alt.Y("BASE:N", sort="-x", title=None),
        color=alt.condition(
            alt.datum.CARGADA == "SÍ",
            alt.value(PALETTE["primary"]),
            alt.value("#CBD5E1"),
        ),
        tooltip=["BASE:N", "CARGADA:N", alt.Tooltip("FILAS:Q", format=",")],
    ).properties(title="Cobertura por base")
    st.altair_chart(_estilar_chart(ch, 220), width="stretch")


def render_figuras_contratos(ci_df: pd.DataFrame):
    """Gráficos de vigencia y otrosí de contratos consultados."""
    if ci_df is None or ci_df.empty:
        return
    enc = ci_df[ci_df["ENCONTRADO"] == "SÍ"]
    if enc.empty:
        return
    c1, c2 = st.columns(2)
    with c1:
        vig = enc["VIGENTE_HOY"].fillna("SIN DATO").value_counts().reset_index()
        vig.columns = ["VIGENCIA", "CANTIDAD"]
        ch1 = alt.Chart(vig).mark_arc(innerRadius=48, outerRadius=78).encode(
            theta=alt.Theta("CANTIDAD:Q"),
            color=alt.Color("VIGENCIA:N", scale=alt.Scale(
                domain=["SÍ", "NO", "SIN DATO"],
                range=[PALETTE["teal"], PALETTE["rose"], PALETTE["muted"]],
            )),
            tooltip=["VIGENCIA:N", "CANTIDAD:Q"],
        ).properties(title="Vigencia de contratos")
        st.altair_chart(_estilar_chart(ch1, 210), width="stretch")
    with c2:
        ot = enc["TIENE_OTROSI"].fillna("NO").value_counts().reset_index()
        ot.columns = ["OTROSI", "CANTIDAD"]
        ch2 = alt.Chart(ot).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=40).encode(
            x=alt.X("OTROSI:N", title="Otrosí"),
            y=alt.Y("CANTIDAD:Q", title="Contratos"),
            color=alt.Color("OTROSI:N", scale=alt.Scale(
                domain=["SÍ", "NO"],
                range=[PALETTE["amber"], PALETTE["primary"]],
            ), legend=None),
            tooltip=["OTROSI:N", "CANTIDAD:Q"],
        ).properties(title="Contratos con otrosí")
        st.altair_chart(_estilar_chart(ch2, 210), width="stretch")


def render_figuras_parametrizacion(analisis_df: pd.DataFrame, cmp_df: pd.DataFrame | None):
    """Panel gráfico minimalista con tipos de tecnología y cruce HAM."""
    if analisis_df is None or analisis_df.empty:
        return
    c1, c2 = st.columns(2)
    with c1:
        tipos = analisis_df["TIPO"].fillna("SIN TIPO").replace("", "SIN TIPO").value_counts().reset_index()
        tipos.columns = ["TIPO", "ITEMS"]
        ch1 = alt.Chart(tipos).mark_arc(innerRadius=48, outerRadius=80).encode(
            theta=alt.Theta("ITEMS:Q"),
            color=alt.Color("TIPO:N", scale=alt.Scale(
                range=[PALETTE["ink"], PALETTE["teal"], PALETTE["sky"],
                       PALETTE["primary"], PALETTE["amber"], PALETTE["emerald"], PALETTE["muted"]]
            )),
            tooltip=["TIPO:N", "ITEMS:Q"],
        ).properties(title="Distribución por tipo")
        st.altair_chart(_estilar_chart(ch1, 230), width="stretch")

    with c2:
        if cmp_df is not None and not cmp_df.empty:
            acc = cmp_df["ACCION"].value_counts().reset_index()
            acc.columns = ["ACCION", "CANTIDAD"]
            dom = ["OK", "PARAMETRIZAR", "ACTUALIZAR TARIFA", "ELIMINAR", "REVISAR", "USAR CÓDIGO HAM"]
            rng = [PALETTE["emerald"], PALETTE["sky"], PALETTE["amber"], PALETTE["rose"], PALETTE["primary"], PALETTE["teal"]]
            ch2 = alt.Chart(acc).mark_bar(cornerRadiusEnd=4, size=18).encode(
                x=alt.X("CANTIDAD:Q", title="Registros"),
                y=alt.Y("ACCION:N", sort="-x", title=None),
                color=alt.Color("ACCION:N", scale=alt.Scale(domain=dom, range=rng), legend=None),
                tooltip=["ACCION:N", "CANTIDAD:Q"],
            ).properties(title="Resultado del cruce HAM")
        else:
            est = analisis_df["ESTADO_CODIGO"].fillna("SIN ESTADO").value_counts().reset_index()
            est.columns = ["ESTADO", "ITEMS"]
            ch2 = alt.Chart(est).mark_bar(cornerRadiusEnd=4, size=18).encode(
                x=alt.X("ITEMS:Q", title="Ítems"),
                y=alt.Y("ESTADO:N", sort="-x", title=None),
                color=alt.value(PALETTE["primary"]),
                tooltip=["ESTADO:N", "ITEMS:Q"],
            ).properties(title="Estado de códigos")
        st.altair_chart(_estilar_chart(ch2, 230), width="stretch")


def render_agente_cards(agentes: list[dict], activo: str | None):
    """Tarjetas limpias con el estado y modelo de cada agente IA."""
    cols = st.columns(max(len(agentes), 1))
    for col, ag in zip(cols, agentes):
        es_activo = ag["nombre"] == activo
        borde = "#0D9488" if es_activo else "#E2E8F0"
        if ag["activo"]:
            badge = "<span class='badge-ok'>Activo</span>" if es_activo else "<span class='badge-info'>Disponible</span>"
        else:
            badge = "<span class='badge-warn'>Sin clave</span>"
        col.markdown(
            f"""<div class="card" style="border:1.5px solid {borde};margin-bottom:8px;">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                    <span class="card-title" style="margin:0;">{ag['nombre']}</span>
                    {badge}
                </div>
                <div class="card-row"><span>Modelo:</span> <code>{ag['modelo']}</code></div>
                <div style="font-size:.78rem;color:#64748B;margin-top:4px;">{ag['descripcion']}</div>
            </div>""",
            unsafe_allow_html=True,
        )


def render_figuras_glosas(por_causa: pd.DataFrame):
    """Gráfico horizontal de valor glosado por causa y responsable."""
    if por_causa is None or por_causa.empty:
        return
    df = por_causa.copy()
    df["VALOR_GLOSADO"] = pd.to_numeric(df["VALOR_GLOSADO"], errors="coerce").fillna(0)
    ch = alt.Chart(df).mark_bar(cornerRadiusEnd=4, size=18).encode(
        x=alt.X("VALOR_GLOSADO:Q", title="Valor glosado ($)"),
        y=alt.Y("CAUSA:N", sort="-x", title=None),
        color=alt.Color("RESPONSABLE:N", scale=alt.Scale(
            range=[PALETTE["rose"], PALETTE["amber"], PALETTE["primary"], PALETTE["teal"]]
        )),
        tooltip=["CAUSA:N", "RESPONSABLE:N", "GLOSAS:Q", alt.Tooltip("VALOR_GLOSADO:Q", format=",.0f")],
    ).properties(title="Valor glosado por causa")
    st.altair_chart(_estilar_chart(ch, 240), width="stretch")
