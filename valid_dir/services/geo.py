from django.conf import settings
import geopandas as gpd
from pathlib import Path
import unicodedata
from rapidfuzz import process, fuzz
import re

ENGINE = "pyogrio"

# arriba de todo en geo.py
def _strip_accents(s: str) -> str:
    return ''.join(
        c for c in unicodedata.normalize('NFD', s)
        if unicodedata.category(c) != 'Mn'
    )

_PREFIXES = re.compile(r'^(avenida|av|avda|calle|c)\.?\s+', flags=re.IGNORECASE)

def normalizar_key(s: str) -> str:
    if not s:
        return ""
    s = s.strip().lower()
    s = _strip_accents(s)
    s = _PREFIXES.sub('', s)           # quita "calle/avenida ..." al inicio
    s = re.sub(r'\s+', ' ', s)         # colapsa espacios
    return s

def _read_layer(name: str):
    return gpd.read_file(Path(settings.DATA_PROD_GPKG), layer=name, engine=ENGINE)

def load_calles(): 
#    """Cargar calles REALES - usar la capa de avenidas temporalmente"""
#    print("⚠️  Capa 'calles' contiene edificios. Usando avenidas como calles temporalmente.")
    return _read_layer("calles")

def load_avenidas(): 
    return _read_layer("avenidas")

def load_chacras(): return _read_layer("chacras")
def load_manzanas(): return _read_layer("manzanas")
def load_edificios(): return _read_layer("edificios")

def normalizar_nombre(s: str) -> str:
    """Versión mejorada para manejar el formato de tus datos"""
    if not s:
        return ""
    
    s = s.strip()
    
    # 1. Quitar números entre paréntesis al final (como (51), (26), etc.)
    s = re.sub(r'\s*\(\d+\)\s*$', '', s)
    
    # 2. Expandir abreviaturas AL PRINCIPIO
    s = re.sub(r'^(av|avda|avd)\.?\s+', 'Avenida ', s, flags=re.IGNORECASE)
    s = re.sub(r'^(c|calle)\.?\s+', 'Calle ', s, flags=re.IGNORECASE)
    
    # 3. Correcciones específicas de nombres
    correcciones = {
        r'\bav\.?\b': 'Avenida',
        r'\bavda\.?\b': 'Avenida', 
        r'\bfelix de azara\b': 'Félix de Azara',
        r'\blopez\b': 'López',
        r'\bmartin\b': 'Martín',
        r'\bjuana manso\b': 'Juana Manso',
        r'\bsan martin\b': 'San Martín',
        r'\broque perez\b': 'Roque Pérez',
        r'\bbartolome mitre\b': 'Bartolomé Mitre',
        r'\bfrancisco de haro\b': 'Francisco de Haro',
    }
    
    for patron, reemplazo in correcciones.items():
        s = re.sub(patron, reemplazo, s, flags=re.IGNORECASE)
    
    # 4. Capitalización inteligente
    palabras = s.split()
    stopwords = {"de", "del", "la", "las", "los", "y", "e", "o", "u", "a", "en"}
    
    resultado = []
    for i, palabra in enumerate(palabras):
        if i > 0 and palabra.lower() in stopwords:
            resultado.append(palabra.lower())
        else:
            resultado.append(palabra.capitalize())
    
    return " ".join(resultado)

def catalogo_vias():
    """Catálogo usando solo avenidas por ahora - VERSIÓN CORREGIDA"""
    calles = load_calles()    
    avenidas = load_avenidas()
    
    print(f"DEBUG: Columnas calles: {list(calles.columns)}")
    print(f"DEBUG: Columnas avenidas: {list(avenidas.columns)}")
    
    # ENCONTRAR COLUMNAS CORRECTAS
    def encontrar_columna(gdf, default):
        if 'avenidas' in gdf.columns:
            return 'avenidas'
        elif 'nombre' in gdf.columns:
            return 'nombre' 
        elif 'calle' in gdf.columns:
            return 'calle'
        else:
            for col in gdf.columns:
                if gdf[col].dtype == 'object' and col not in ['id', 'geometry']:
                    return col
            return default
    
    col_calles = encontrar_columna(calles, calles.columns[1] if len(calles.columns) > 1 else calles.columns[0])
    col_avenidas = encontrar_columna(avenidas, avenidas.columns[1] if len(avenidas.columns) > 1 else avenidas.columns[0])
    
    vias = []

    # Nombres genéricos a excluir
    excluir = {'avenida', 'av', 'avda', 'calle', 'calle ', ' ', ''}
    
        # Procesar calles
    for nombre in calles[col_calles].astype(str):
        if (nombre and nombre.strip() and nombre != 'None' and 
            normalizar_nombre(nombre).lower() not in excluir):
            nombre_normalizado = normalizar_nombre(nombre)
            if nombre_normalizado and nombre_normalizado.strip():
                vias.append((nombre_normalizado, nombre, "CALLE"))

    # Procesar avenidas  
    for nombre in avenidas[col_avenidas].astype(str):
        if (nombre and nombre.strip() and nombre != 'None' and 
            normalizar_nombre(nombre).lower() not in excluir):
            nombre_normalizado = normalizar_nombre(nombre)
            if nombre_normalizado and nombre_normalizado.strip():
                vias.append((nombre_normalizado, nombre, "AVENIDA"))
    
        # --- NUEVA CONSTRUCCIÓN DEL CATÁLOGO ---
    cat = {}  # key -> list[(pretty, tipo)]

    def _add(nombre, tipo):
        if not nombre:
            return
        pretty = normalizar_nombre(nombre)
        key    = normalizar_key(pretty)
        if not key:
            return
        cat.setdefault(key, [])
        if (pretty, tipo) not in cat[key]:
            cat[key].append((pretty, tipo))

    # Agregar cada vía procesada
    for nrm, orig, tipo in vias:
        _add(orig, tipo)

    print(f"✅ Catálogo creado con {len(cat)} claves únicas (keys)")
    if cat:
        primeras = list(cat.items())[:5]
        print("📋 Primeras 5 claves:")
        for k, v in primeras:
            print(f"   {k:30} -> {v}")

    return cat

def _preferencia_tipo(q: str):
    if re.search(r'^\s*(av|avda|avenida)\b', q, re.I): return "AVENIDA"
    if re.search(r'^\s*(c|calle)\b', q, re.I):        return "CALLE"
    return None

def buscar_via_fuzzy(q: str, cat: dict, base_cut=80):
    """Devuelve:
       - ok: bool
       - best: (nombre_pretty, tipo) si hay elección automática
       - candidatos: lista[(nombre_pretty, tipo)] si hay ambigüedad
       - score: int
    """
    if not q:
        return {"ok": False, "score": 0}

    pref = _preferencia_tipo(q)
    kq = normalizar_key(q)
    keys = list(cat.keys())

    # 1) exact / contains por key
    kmatch = None
    if kq in cat:
        kmatch = kq
        score = 100
    else:
        for k in keys:
            if kq in k or k in kq:
                kmatch = k
                score = 95
                break

    # 2) sino, fuzzy por key
    if not kmatch:
        kmatch, score, _ = process.extractOne(kq, keys, scorer=fuzz.token_set_ratio)
        score = int(score)

    # Umbral dinámico para evitar falsos positivos con textos cortos
    min_cut = max(base_cut, 85 if len(kq) <= 6 else 80)
    if score < min_cut:
        return {"ok": False, "score": score}

    # 3) Resolver candidatos de esa key
    candidatos = list(cat[kmatch])  # [('Calle San Martín','CALLE'), ('Avenida San Martín','AVENIDA'), ...]

    if pref:
        # prioriza el tipo pedido por el usuario
        candidatos.sort(key=lambda t: t[1] != pref)

    # Si hay una sola opción o la primera coincide con la preferencia, seleccionamos best
    if len(candidatos) == 1 or (pref and candidatos[0][1] == pref):
        return {"ok": True, "best": candidatos[0], "candidatos": candidatos, "score": score}

    # Si hay varias y el usuario no especificó tipo, devolvemos ambigüedad con opciones
    return {"ok": True, "best": None, "candidatos": candidatos, "score": score}

"""def buscar_via_fuzzy(q: str, cat: dict, base_cut=80):
    kq = normalizar_key(q)
    keys = list(cat.keys())

    # exact/contains por key
    for k in [kq] + [k for k in keys if kq in k or k in kq]:
        if k in cat:
            # preferí tipo según lo que escribió el usuario (si puso 'av' o 'calle')
            pref = "AVENIDA" if re.search(r'^\s*(av|avda|avenida)\b', q, re.I) else \
                   "CALLE"   if re.search(r'^\s*(c|calle)\b', q, re.I) else None
            cand = cat[k]
            if pref:
                cand = sorted(cand, key=lambda t: t[1] != pref)
            return {"ok": True, "candidatos": cand, "score": 95}

    # fuzzy por key
    from rapidfuzz import process, fuzz
    mk, score, _ = process.extractOne(kq, keys, scorer=fuzz.token_set_ratio)
    min_cut = max(base_cut, 85 if len(kq) <= 6 else 80)
    if score >= min_cut:
        cand = cat[mk]
        return {"ok": True, "candidatos": cand, "score": int(score)}

    return {"ok": False, "score": int(score)}"""

"""def buscar_via_fuzzy(q: str, cat: dict, score_cut=80):
    qn = normalizar_nombre(q)
    choices = list(cat.keys())

    if not choices: 
        return {"ok": False, "score": 0}
    
    # Primero buscar match exacto o que contenga la consulta
    for choice in choices:
        if qn.lower() in choice.lower() or choice.lower() in qn.lower():
            orig, tipo = cat[choice]
            print(f"🎯 Match por contenido: '{qn}' -> '{choice}'")
            return {"ok": True, "match": orig, "tipo": tipo, "score": 95}
    
    # Si no hay match por contenido, usar fuzzy
    match, score, _ = process.extractOne(qn, choices, scorer=fuzz.WRatio)
    print(f"🔍 Búsqueda: '{q}' -> '{qn}' | Match: '{match}' | Score: {score}")
    
    # Aumentar score cut para evitar matches parciales débiles
    if score >= max(score_cut, 85):  # ← Mínimo 85 de score
        orig, tipo = cat[match]
        return {"ok": True, "match": orig, "tipo": tipo, "score": score}
    
    return {"ok": False, "score": score}"""

def existe_calle(nombre: str) -> bool:
    cat = catalogo_vias()
    qn = normalizar_nombre(nombre)
    return qn in cat


# --- CACHE GLOBAL DEL CATÁLOGO ---
# from pathlib import Path
# from django.conf import settings

_CAT = {"path": None, "mtime": None, "cat": None}

def _build_catalog():
    calles   = load_calles()
    avenidas = load_avenidas()

    def pick_name_col(gdf):
        for c in ("calle", "avenidas", "nombre"):
            if c in gdf.columns:
                return c
        for col in gdf.columns:
            if gdf[col].dtype == 'object' and col not in ('id', 'geometry'):
                return col
        return gdf.columns[0]

    col_c = pick_name_col(calles)
    col_a = pick_name_col(avenidas)

    excluir = {'avenida', 'av', 'avda', 'calle', ' ', ''}

    cat = {}
    def _add(nombre, tipo):
        if not nombre:
            return
        pretty = normalizar_nombre(nombre)
        key = normalizar_key(pretty)
        if key and key not in excluir:
            if key not in cat or len(pretty) > len(cat[key][0]):
                cat[key] = (pretty, tipo)

    for n in calles[col_c].astype(str):   _add(n, "CALLE")
    for n in avenidas[col_a].astype(str): _add(n, "AVENIDA")

    return cat

def catalogo_vias():
    p = Path(settings.DATA_PROD_GPKG).resolve()
    mtime = p.stat().st_mtime
    if _CAT["path"] != str(p) or _CAT["mtime"] != mtime or _CAT["cat"] is None:
        _CAT["path"] = str(p)
        _CAT["mtime"] = mtime
        _CAT["cat"] = _build_catalog()
        print(f"✅ Catálogo cargado: {len(_CAT['cat'])} vías (mtime={mtime})")
    return _CAT["cat"]

# geo.py
def reset_catalogo():
    """Forzar que se recalcule el catálogo en el próximo llamado."""
    _CAT["path"] = None
    _CAT["mtime"] = None
    _CAT["cat"] = None

