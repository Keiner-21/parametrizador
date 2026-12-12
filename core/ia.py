"""Agente IA (OpenRouter, Claude o ChatGPT) para decidir códigos dudosos y responder preguntas.

Regla clave: la IA SOLO puede elegir entre códigos candidatos que salen de tu base
(así no se inventa códigos)."""
import json
import re

import config

PROMPT_SISTEMA = """Eres un parametrizador experto de servicios de salud en Colombia que trabaja para una EPS.
Conoces la CUPS (Resolución 2706 de 2025, vigente desde el 1 de enero de 2026) y sus anexos técnicos
(lista tabular, anexo 3 población indígena, anexo 4 otras prestaciones, anexo 5 intervenciones colectivas),
los subcódigos HAM, CUMS/INVIMA, insumos, paquetes y apoyos logísticos.

Tu trabajo: dado un ítem del anexo tarifario de un prestador (código y descripción del prestador) y una lista
de CANDIDATOS sacados de la base oficial de la EPS, eliges el candidato que mejor corresponde.

Reglas:
1. Solo puedes responder con un código que esté en la lista de candidatos. Nunca inventes códigos.
2. Prefiere el código vigente. Si el prestador describe una variante específica (telemedicina, pediátrico,
   énfasis, número de sesiones, extramural, por km, etc.) y existe un subcódigo que la describe, elige el subcódigo.
3. Si ningún candidato corresponde de verdad, responde codigo = "" y explica qué buscar.
4. Fíjate en la técnica (FISH vs CISH vs IHQ), la muestra (sangre, orina, LCR), la vía y el profesional.
5. Responde SOLO un JSON: {"codigo": "...", "confianza": 0-100, "razon": "explicación corta en español sencillo"}
"""

PROMPT_CHAT = """Eres un asistente experto en parametrización de servicios de salud en Colombia (CUPS 2026 -
Res. 2706 de 2025, subcódigos, CUMS, INVIMA, anexos tarifarios, HAM). Respondes en español, corto y en
lenguaje sencillo, con analogías cuando ayuden. Si te dan datos del análisis actual, úsalos. Si no estás
seguro de un código, dilo y sugiere cómo verificarlo en la traza o en la lista tabular; nunca inventes códigos."""


def proveedores_disponibles() -> list:
    p = []
    if config.OPENROUTER_API_KEY:
        p.append("OpenRouter")
    if config.ANTHROPIC_API_KEY:
        p.append("Claude")
    if config.OPENAI_API_KEY:
        p.append("ChatGPT")
    return p


OPENROUTER_FREE_FALLBACKS = [
    "meta/muse-ember-1.1:free",
    "nvidia/nemotron-3.5-super-vl:free",
    "nvidia/nemotron-3.5-lightning:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
]


def _llamar_openai_compatible(api_key: str, model: str, sistema: str, mensajes: list,
                              max_tokens: int, base_url: str | None = None) -> str:
    from openai import OpenAI
    kwargs = {"api_key": api_key}
    if base_url:
        kwargs["base_url"] = base_url
    cli = OpenAI(**kwargs)
    r = cli.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        messages=[{"role": "system", "content": sistema}] + mensajes,
    )
    return (r.choices[0].message.content or "").strip()


def _llamar_openrouter(sistema: str, mensajes: list, max_tokens: int) -> str:
    modelo_cfg = (config.OPENROUTER_MODEL or "meta/muse-ember-1.1:free").strip()
    modelos = [modelo_cfg]
    if modelo_cfg == "openrouter/free" or modelo_cfg.endswith(":free"):
        modelos += [m for m in OPENROUTER_FREE_FALLBACKS if m not in modelos]
    ultimo_err = None
    # Algunos modelos gratuitos son de razonamiento y necesitan >=1200 tokens para no devolver content=None
    toks = max(max_tokens, 1200)
    for mid in modelos:
        try:
            txt = _llamar_openai_compatible(
                config.OPENROUTER_API_KEY, mid, sistema, mensajes, toks, "https://openrouter.ai/api/v1"
            )
            if txt:
                return txt
            ultimo_err = RuntimeError(f"El modelo {mid} devolvió respuesta vacía.")
        except Exception as e:  # noqa: BLE001
            ultimo_err = e
    raise RuntimeError(f"No se pudo obtener respuesta de OpenRouter: {ultimo_err}")


def _llamar(proveedor: str, sistema: str, mensajes: list, max_tokens: int = 800) -> str:
    if proveedor == "Claude":
        import anthropic
        cli = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
        r = cli.messages.create(model=config.CLAUDE_MODEL, max_tokens=max_tokens,
                                system=sistema, messages=mensajes)
        return "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
    if proveedor == "ChatGPT":
        return _llamar_openai_compatible(config.OPENAI_API_KEY, config.OPENAI_MODEL, sistema, mensajes, max_tokens)
    if proveedor == "OpenRouter":
        return _llamar_openrouter(sistema, mensajes, max_tokens)
    raise ValueError("Proveedor de IA no configurado")


def decidir_codigo(proveedor: str, codigo_anexo: str, descripcion: str, candidatos: list) -> dict:
    """candidatos: [(codigo, descripcion, tipo, puntaje)]"""
    lista = "\n".join(f"- {c[0]} | {c[2]} | {c[1]}" for c in candidatos)
    msg = (f"Ítem del prestador:\n  código: {codigo_anexo or '(sin código)'}\n  descripción: {descripcion}\n\n"
           f"Candidatos:\n{lista}\n\nResponde solo el JSON.")
    txt = _llamar(proveedor, PROMPT_SISTEMA, [{"role": "user", "content": msg}], 400)
    m = re.search(r"\{.*\}", txt or "", re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        d = {}
    validos = {c[0].upper() for c in candidatos}
    cod = str(d.get("codigo", "")).strip().upper()
    if cod and cod not in validos:
        d = {"codigo": "", "confianza": 0, "razon": f"La IA propuso {cod}, que no está en la base. Se descarta."}
    return {"codigo": cod if cod in validos else "", "confianza": d.get("confianza", 0),
            "razon": d.get("razon", txt[:300] if txt else "")}


def chatear(proveedor: str, historial: list, contexto: str = "") -> str:
    sistema = PROMPT_CHAT + (f"\n\nContexto del análisis actual:\n{contexto[:15000]}" if contexto else "")
    return _llamar(proveedor, sistema, historial, 1200)
