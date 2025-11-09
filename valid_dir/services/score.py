# valid_dir/services/score.py (o dentro de geo.py si preferís)
from rapidfuzz import fuzz, process
import re
from .geo import normalizar_key

def preferencia_tipo(query: str):
    if re.search(r'^\s*(av|avda|avenida)\b', query, re.I): return "AVENIDA"
    if re.search(r'^\s*(c|calle)\b', query, re.I):         return "CALLE"
    return None

def calc_score(kq: str, key: str, tipo_candidato: str, pref_tipo: str|None, base_cut=80):
    # base fuzzy con permutas ("san luis" vs "calle san luis")
    base = fuzz.token_set_ratio(kq, key)  # 0..100

    bonus = 0
    if kq == key:
        bonus += 10  # exact key
    elif kq in key or key in kq:
        bonus += 5   # contiene por key

    if pref_tipo and pref_tipo == tipo_candidato:
        bonus += 5   # coincide con lo que escribió el usuario

    # penalizaciones simples y explicables
    if len(kq) <= 5:
        bonus -= 5   # strings muy cortos: más exigencia

    # diferencia de longitudes (hasta -5)
    bonus -= min(5, abs(len(kq) - len(key)) // 6)

    s = max(0, min(100, int(base + bonus)))
    return s

def top_matches(query: str, catalogo: dict, k=5, base_cut=70):
    """
    catalogo: dict key_norm -> (pretty, tipo)
    retorna lista [(pretty, tipo, score)] ordenados
    """
    if not query or not catalogo:
        return []

    pref = preferencia_tipo(query)
    keys = list(catalogo.keys())

    # candidatos por fuzzy (rápido)
    raw = process.extract(
        query, keys, scorer=fuzz.token_set_ratio, limit=max(k*3, 10)
    )

    # recalcular score con nuestra función y reordenar
    ranked = []
    for match_key, _score, _ in raw:
        pretty, tipo = catalogo[match_key]
        s = calc_score(query, match_key, tipo, pref)
        if s >= base_cut:
            ranked.append((pretty, tipo, s))

    # prioridad por tipo preferido y luego score
    ranked.sort(key=lambda t: (pref and t[1]!=pref, -t[2], t[0]))
    # quedate con top-k finales
    return ranked[:k]
