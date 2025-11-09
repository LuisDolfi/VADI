import re
from dataclasses import dataclass, asdict
from .geo import catalogo_vias, buscar_via_fuzzy, normalizar_nombre, load_chacras, load_manzanas
import logging
from .score import top_matches
from django.shortcuts import render


# regex sencillas para extraer piezas
RE_ALTURA  = re.compile(r"\b(\d{1,5})\b")
RE_CHACRA  = re.compile(r"\bCHACRA\s+(\d+)\b", re.I)
RE_MANZ    = re.compile(r"\bMANZ(ANA)?\s*([A-Z])\b", re.I)
RE_ENTRE   = re.compile(r"\bENTRE\s+(.+?)\s+Y\s+(.+)$", re.I)

@dataclass
class EstadoDireccion:
    via: str|None = None
    via_tipo: str|None = None
    altura: int|None = None
    chacra: str|None = None
    manzana: str|None = None
    entre1: str|None = None
    entre2: str|None = None
    falta: list = None
    sugerencias: dict = None
    valida: bool = False
    motivo: str|None = None

def parsear(texto: str) -> EstadoDireccion:
    e = EstadoDireccion(falta=[], sugerencias={})
    t = " " + normalizar_nombre(texto) + " "

    # altura
    m = RE_ALTURA.search(t)
    if m: e.altura = int(m.group(1))

    # chacra y manzana (si vienen)
    mc = RE_CHACRA.search(t);  e.chacra  = mc.group(1) if mc else None
    mm = RE_MANZ.search(t);    e.manzana = mm.group(2) if mm else None

    # entre calles
    me = RE_ENTRE.search(texto)
    if me:
        e.entre1 = me.group(1).strip()
        e.entre2 = me.group(2).strip()

    # vía principal = texto sin etiquetas obvias
    base = re.sub(RE_ENTRE, " ", texto)
    base = re.sub(RE_CHACRA, " ", base)
    base = re.sub(RE_MANZ, " ", base)
    base = re.sub(RE_ALTURA, " ", base)
    via_txt = normalizar_nombre(base)
    e.via = via_txt if via_txt else None
    return e

"""def validar(e: EstadoDireccion):
    cat = catalogo_vias()

    # 1) vía (calle/avenida)
    if not e.via:
        e.falta.append("via")
    else:
        hit = buscar_via_fuzzy(e.via, cat, base_cut=80)
        if hit["ok"]:
            e.via = hit["match"]; e.via_tipo = hit["tipo"]
            if hit["score"] < 95:
                e.sugerencias["via"] = {"propuesta": hit["match"], "score": hit["score"]}
        else:
            e.motivo = "Calle/Avenida no encontrada"
            e.sugerencias["via"] = {"propuesta": None, "score": hit["score"]}

    # 2) chacra / manzana (si el caso incluye)
    if e.chacra:
        ch = load_chacras()
        col = "nro" if "nro" in ch.columns else [c for c in ch.columns if "chacra" in c.lower()][0]
        if not (ch[col].astype(str) == str(e.chacra)).any():
            e.motivo = f"Chacra {e.chacra} inexistente"

    if e.manzana:
        mz = load_manzanas()
        # heurística de columna con letra
        cand_cols = [c for c in mz.columns if "manz" in c.lower() or "letra" in c.lower()]
        if cand_cols:
            colm = cand_cols[0]
            if not (mz[colm].astype(str).str.upper() == e.manzana.upper()).any():
                e.motivo = f"Manzana {e.manzana} inexistente"

    # 3) altura opcional (por ahora sólo exigimos si el usuario la incluyó y no es numérica)
    if "altura" in (e.falta or []):
        pass

    # estado final
    e.valida = (e.motivo is None) and ("via" not in (e.falta or []))
    return e"""

def validar(request):
    # ...
    q_via = request.POST.get("direccion", "").strip()
    cat = catalogo_vias()

    mejor_pretty = None
    mejor_tipo   = None
    sugerencias  = []
    score        = 0
    status       = "baja"

    # 1) fuzzy rápido (tu función actual)
    res = buscar_via_fuzzy(q_via, cat)  # sin score_cut si te daba error

    if res.get("ok"):
        mejor_pretty = res.get("match")
        mejor_tipo   = res.get("tipo", "")
        score        = int(res.get("score", 0))
        status       = "exacta" if score >= 98 else ("alta" if score >= 90 else "media")
    else:
        # 2) si no hubo match, probá candidatos con el scorer mejorado
        try:
            cand = top_matches(q_via, cat, k=5)
        except Exception:
            cand = []

        if cand:
            mejor_pretty, mejor_tipo, score = cand[0]
            score = int(score)
            if score >= 90:
                status = "alta"
                sugerencias = cand[1:3]
            elif score >= 75:
                status = "media"
                sugerencias = cand[1:5]
            else:
                status = "baja"
                sugerencias = cand[:5]
        else:
            status = "baja"
            score  = 0
            sugerencias = []

    ctx = {
        "ingresada": q_via,
        "normalizada": mejor_pretty or "",
        "tipo_via": mejor_tipo or "",
        "score": score,
        "status": status,
        "color": {"exacta":"green","alta":"green","media":"orange","baja":"red"}[status],
        "sugerencias": sugerencias,  # lista de (pretty, tipo, score)
    }
    return render(request, "resultado.html", ctx)

# Orquestador

log = logging.getLogger(__name__)
def evaluar_direccion(texto: str) -> dict:
    log.warning("USANDO NUEVO VALIDADOR (evaluar_direccion)")
    ...

def evaluar_direccion(texto: str) -> dict:
    e = parsear(texto)
    e = validar(e)
    out = asdict(e)
    # qué falta para completar
    faltan = []
    if not e.via:     faltan.append("calle/avenida")
    if e.altura is None: faltan.append("altura (si corresponde)")
    out["falta"] = faltan
    return out
def existe_calle(nombre: str) -> bool:
    """Función simple para compatibilidad con views.py"""
    cat = catalogo_vias()
    qn = normalizar_nombre(nombre)
    return qn in cat