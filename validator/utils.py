# validator/utils.py
#--------------------------
#   Normalizo direcciones
#--------------------------
import re

ABREVIATURAS = {
    r"\bav\.?\b": "Avenida",
    r"\bavda\.?\b": "Avenida",
    r"\bc\/?\b": "Calle",
    r"\bcalle\b": "Calle",
    r"\bfelix de azara\b": "Félix de Azara",  # ajuste con tilde
}

CORRECCIONES_NOMBRES = {
    r"\bfelix de azara\b": "Félix de Azara",
    r"\blopez torres\b": "López Torres",
    r"\bsan martin\b": "San Martín",
}

# --- palabras que NO capitalizamos en medio de la frase ---

STOPWORDS_MIN = {"de","del","la","las","los","y","e","o","u","a","en"}

#------ Primera Letra Capital -------

def capitalizar_es(t: str) -> str:
    partes = t.split()
    out = []
    for i, p in enumerate(partes):
        out.append(p if (i > 0 and p in STOPWORDS_MIN) else p[:1].upper() + p[1:])
    return " ".join(out)

#------ Normalización del texto ------

def normalizar_texto(s: str) -> str:
    t = " ".join(s.strip().lower().split())

    # --- Especiales que comen el punto y el espacio ---
    # “av.” / “av” / “avda.” / “avda” -> “Avenida ” (sin punto)
    t = re.sub(r"\b(?:av|avda)\.?\s+", "Avenida ", t, flags=re.IGNORECASE)
    # “c/” / “c.” / “c ” -> “Calle ” (sin punto)
    t = re.sub(r"\b(?:c/|c)\.?\s+", "Calle ", t, flags=re.IGNORECASE)

    # --- Aplico diccionario de abreviaturas genéricas ---
    for patron, repl in ABREVIATURAS.items():
        t = re.sub(patron, repl, t, flags=re.IGNORECASE)
        # Limpieza de espacios sobrantes
        t = re.sub(r"\s{2,}", " ", t).strip()

    # --- Correcciones finas de nombres con acento ---
    for patron, repl in CORRECCIONES_NOMBRES.items():
        t = re.sub(patron, repl, t, flags=re.IGNORECASE)

    return capitalizar_es(t)

#------ Muestra los componentes (calle, altura, CP, etc)

def parsear_componentes(s: str):
    calle = altura = barrio = cp = ""
    
    # Calle + altura
    m = re.search(r"(.+?)\s+(\d{1,6})(?:\D|$)", s)
    if m:
        calle = m.group(1).strip(", ")
        altura = m.group(2).strip()
    
    # Barrio: "B° X" o "Barrio X"
    b = re.search(r"(?:barrio|b°)\s*([A-Za-zÁÉÍÓÚÑ\s]+)", s, re.IGNORECASE)
    if b:
        barrio = re.sub(r"\s+", " ", b.group(1)).strip()

        # Fallback de barrio sin prefijo (toma 2º segmento razonable)
    if not barrio:
        parts = [p.strip() for p in s.split(",")]
        if len(parts) >= 2:
            cand = parts[1].strip(" .")
            if (not re.fullmatch(r"[A-HJ-NP-Z]\d{4}[A-Z]{3}", cand, re.IGNORECASE)
                and not re.fullmatch(r"\d{4}", cand)
                and cand.lower() not in {"posadas", "misiones", "argentina"}):
                barrio = capitalizar_es(cand)
                
     # CP/CPA — buscar primero en el último segmento (después de la última coma)
    tail = s.split(",")[-1]
    m = re.search(r"\b([A-HJ-NP-Z]\d{4}[A-Z]{3})\b", tail, re.IGNORECASE)
    if m:
        cp = m.group(1).upper()
    else:
        # Último 4 dígitos que NO sea la altura
        cands = [mm.group(0) for mm in re.finditer(r"\b\d{4}\b", s)]
        cands = [x for x in cands if x != altura]
        if cands:
            cp = cands[-1]

    return calle, altura, barrio, cp
