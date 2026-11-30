"""Resuelve un código del anexo: qué tipo es, si está vigente y cuál es su homólogo."""
from rapidfuzz import fuzz, process

from config import UMBRAL_SIMILITUD_OK, UMBRAL_SUGERENCIA
from core.utils import norm_codigo, norm_texto, texto, es_codigo, base_numerica

VIGENTE = "VIGENTE"
HOMOLOGADO = "HOMOLOGADO"
ELIMINADO = "ELIMINADO"
DESAGREGADO = "DESAGREGADO (VARIOS)"
NO_ENCONTRADO = "NO ENCONTRADO"
SUGERIDO = "SUGERIDO POR DESCRIPCION"
PROPIO = "CODIGO PROPIO -> BASE CUPS"
SUBCOD = "SUBCODIGO ASIGNADO POR DESCRIPCION"


def similitud(a: str, b: str) -> int:
    a, b = norm_texto(a), norm_texto(b)
    if not a or not b:
        return 0
    return int(round(0.4 * fuzz.ratio(a, b) + 0.3 * fuzz.token_sort_ratio(a, b)
                     + 0.3 * fuzz.token_set_ratio(a, b)))


# Preferencia cuando dos códigos se parecen igual (los paquetes van de últimos)
_PRIORIDAD_TIPO = {"APOYO_LOGISTICO": 3, "SUBCODIGOS": 2, "CUPS": 2, "PAQUETE": -4}


def _res(**kw):
    r = {"tipo": "", "codigo_vigente": "", "descripcion_ham": "", "estado_codigo": NO_ENCONTRADO,
         "detalle": "", "alternativas": [], "fuente": ""}
    r.update(kw)
    return r


def buscar_por_descripcion(base, descripcion: str, limite: int = 5, tipos=None):
    """Devuelve [(codigo, descripcion, tipo, puntaje)] más parecidos."""
    q = norm_texto(descripcion)
    if not q:
        return []
    idxs = range(len(base.desc_textos))
    if tipos:
        idxs = [i for i in idxs if base.desc_tipos[i] in tipos]
        choices = {i: base.desc_textos[i] for i in idxs}
    else:
        choices = dict(enumerate(base.desc_textos))
    hits = process.extract(q, choices, scorer=fuzz.WRatio, limit=limite * 4)
    out = []
    for _, _, i in hits:
        out.append((base.desc_codigos[i], base.desc_orig[i], base.desc_tipos[i],
                    similitud(descripcion, base.desc_orig[i])))
    out.sort(key=lambda x: -(x[3] + _PRIORIDAD_TIPO.get(x[2], 0)))
    vistos, res = set(), []
    for o in out:
        if o[0] not in vistos:
            vistos.add(o[0])
            res.append(o)
    return res[:limite]


def _desc_cups(base, codigo):
    filas = base.idx_2025.get(codigo)
    if filas:
        return base.traza.at[filas[0], "desc2025"]
    s = base.servicios.get(codigo)
    return s["desc"] if s else ""


def _por_traza(base, cod):
    """CUPS con la trazabilidad 2021-2025 del libro."""
    if cod in base.idx_2025:
        return _res(tipo="CUPS", codigo_vigente=cod, descripcion_ham=_desc_cups(base, cod),
                    estado_codigo=VIGENTE, fuente="Traza 2025")
    filas = base.idx_antes.get(cod)
    if not filas:
        return None
    vig, elim = [], []
    for i in sorted(filas):
        r = base.traza.loc[i]
        if r.k2025:
            vig.append(r.k2025)
        else:
            elim.append(r.v2025 or r.cob2025)
    vig = list(dict.fromkeys(vig))
    if len(vig) == 1:
        return _res(tipo="CUPS", codigo_vigente=vig[0], descripcion_ham=_desc_cups(base, vig[0]),
                    estado_codigo=HOMOLOGADO, detalle=f"{cod} cambió a {vig[0]}", fuente="Traza 2021-2025")
    if len(vig) > 1:
        alts = [(v, _desc_cups(base, v), "CUPS", 0) for v in vig]
        return _res(tipo="CUPS", estado_codigo=DESAGREGADO, alternativas=alts,
                    detalle=f"{cod} se desagrega en: {', '.join(vig)}", fuente="Traza 2021-2025")
    motivo = next((e for e in elim if e), "Eliminado")
    return _res(tipo="CUPS", estado_codigo=ELIMINADO, detalle=motivo[:250], fuente="Traza 2021-2025")


def _por_traza_ministerio(base, cod):
    """Códigos viejos (2014-2020) siguiendo la cadena de la Traza del Ministerio."""
    actual, visitados = cod, set()
    for _ in range(20):
        if actual in visitados:
            break
        visitados.add(actual)
        filas = base.idx_min.get(actual)
        if not filas:
            break
        sub = base.traza_min.loc[filas]
        sub = sub[sub.anio_a == sub.anio_a.max()]
        vig = [norm_codigo(v) for v in sub.vig2026 if es_codigo(v)]
        if vig:
            vig = list(dict.fromkeys(vig))
            if len(vig) == 1:
                v = vig[0]
                return _res(tipo="CUPS", codigo_vigente=v, descripcion_ham=_desc_cups(base, v),
                            estado_codigo=HOMOLOGADO if v != cod else VIGENTE,
                            detalle=f"{cod} -> {v} (Traza Ministerio)", fuente="Traza Ministerio")
            return _res(tipo="CUPS", estado_codigo=DESAGREGADO,
                        alternativas=[(v, _desc_cups(base, v), "CUPS", 0) for v in vig],
                        detalle=f"{cod} se desagrega en: {', '.join(vig)}", fuente="Traza Ministerio")
        txt = " ".join(texto(v) for v in sub.vig2026 if texto(v))
        if "ELIMINA" in txt.upper():
            return _res(tipo="CUPS", estado_codigo=ELIMINADO, detalle=txt[:250], fuente="Traza Ministerio")
        siguiente = [c for c in sub.cod_b if c and c != actual]
        if not siguiente:
            ultimo = int(sub.anio_b.max()) if sub.anio_b.notna().any() else ""
            return _res(tipo="CUPS", estado_codigo=NO_ENCONTRADO,
                        detalle=f"{cod} no aparece vigente en 2026 (última vez en {ultimo}). Revisar anexos 3-7 de la CUPS.",
                        fuente="Traza Ministerio")
        actual = siguiente[0]
    return None


def resolver_codigo(base, codigo_anexo, descripcion_anexo: str = "") -> dict:
    cod = norm_codigo(codigo_anexo)
    if cod:
        cu = cod.upper()
        if cu in base.apoyos:
            return _res(tipo="APOYO_LOGISTICO", codigo_vigente=cu, descripcion_ham=base.apoyos[cu]["desc"],
                        estado_codigo=VIGENTE, fuente="Maestro apoyos")
        if cu in base.medicamentos:
            m = base.medicamentos[cu]
            return _res(tipo="CUMS", codigo_vigente=cu, descripcion_ham=m["desc"],
                        estado_codigo=VIGENTE, fuente="Maestro medicamentos",
                        detalle=f"Expediente {m['expediente']} ATC {m['atc']}")
        if cu in base.subcodigos:
            s = base.subcodigos[cu]
            est = VIGENTE if s["activo"].lower() in ("true", "sí", "si", "1") else "INACTIVO"
            return _res(tipo="SUBCODIGOS", codigo_vigente=cu, descripcion_ham=s["desc"],
                        estado_codigo=est, fuente="Maestro subcódigos", detalle=f"Base {s['base']}")
        r = _por_traza(base, cod)
        if r:
            return r
        if cu in base.servicios:
            return _res(tipo="CUPS", codigo_vigente=cu, descripcion_ham=base.servicios[cu]["desc"],
                        estado_codigo=VIGENTE, fuente="Maestro servicios HAM")
        if cu in base.insumos:
            return _res(tipo="INSUMOS_DISPOSITIVOS", codigo_vigente=cu, descripcion_ham=base.insumos[cu]["desc"],
                        estado_codigo=VIGENTE, fuente="Maestro insumos")
        if cu in base.paquetes:
            return _res(tipo="PAQUETE", codigo_vigente=cu, descripcion_ham=base.paquetes[cu]["desc"],
                        estado_codigo=VIGENTE, fuente="Maestro paquetes")
        r = _por_traza_ministerio(base, cod)
        if r and r["estado_codigo"] != NO_ENCONTRADO:
            return r
        # Código propio del prestador tipo 890208NSP -> base 890208
        b = base_numerica(cod)
        if b and b != cod:
            rb = _por_traza(base, b)
            if rb and rb["codigo_vigente"]:
                rb.update(estado_codigo=PROPIO, detalle=f"Código propio {cod}; base CUPS {rb['codigo_vigente']}")
                return rb
        if r:
            return r
    # Sin código o no encontrado: sugerir por descripción
    if descripcion_anexo:
        alts = buscar_por_descripcion(base, descripcion_anexo)
        if alts and alts[0][3] >= UMBRAL_SUGERENCIA:
            c, d, t, p = alts[0]
            exacto = resolver_codigo(base, c)  # para tomar el tipo y la descripción HAM correctos
            if exacto["codigo_vigente"]:
                c, d, t = exacto["codigo_vigente"], exacto["descripcion_ham"], exacto["tipo"]
            return _res(tipo=t, codigo_vigente=c, descripcion_ham=d, estado_codigo=SUGERIDO,
                        alternativas=alts, detalle=f"Parecido {p}% por descripción",
                        fuente="Búsqueda por descripción", similitud=p)
        return _res(alternativas=alts, detalle="Sin coincidencias claras; revisar manualmente o con IA")
    return _res(detalle="Fila sin código ni descripción")


def revisar_subcodigo(base, res: dict, descripcion_anexo: str) -> dict:
    """Si la descripción del prestador no se parece a la del CUPS, propone subcódigos de ese CUPS."""
    cod = res.get("codigo_vigente")
    if res.get("tipo") != "CUPS" or not cod or not descripcion_anexo:
        return res
    sim = similitud(descripcion_anexo, res.get("descripcion_ham", ""))
    res["similitud"] = sim
    subs = base.subs_por_base.get(cod, [])
    if not subs or sim >= UMBRAL_SIMILITUD_OK + 10:
        return res
    cands = sorted(((s, base.subcodigos[s]["desc"], "SUBCODIGOS", similitud(descripcion_anexo, base.subcodigos[s]["desc"]))
                    for s in subs), key=lambda x: -x[3])[:5]
    if cands and cands[0][3] > sim + 5:
        res["alternativas"] = cands + [a for a in res.get("alternativas", []) if a[0] not in {c[0] for c in cands}]
        mejor = cands[0]
        # Solo se SUGIERE: la decisión de usar subcódigo la toma el parametrizador
        res["detalle"] = (res.get("detalle", "") + f" | Posible subcódigo {mejor[0]} ({mejor[3]}%)").strip(" |")
        res["sugiere_subcodigo"] = mejor[3] >= 95
    return res
