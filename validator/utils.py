# validator/utils.py
#--------------------------
#   Normalizo direcciones
#--------------------------
import re

ABREVIATURAS = {
    r"\bav\.?\b": "Avenida",
    r"\bavda\.?\b": "Avenida",
    r"\bcalle\b": "Calle",
    r"\bfelix de azara\b": "Félix de Azara",  # ajuste con tilde
}

CORRECCIONES_NOMBRES = {
    r"\bfelix de azara\b": "Félix de Azara",
    r"\blopez torres\b": "López Torres",
    r"\bsan martin\b": "San Martín",
    r"\bsan matrin\b": "San Martín",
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

    # Expandir AL INICIO DE SEGMENTO (inicio o luego de coma+espacio)
    # Av., Avda., Av  -> Avenida
    t = re.sub(r'(?:(?<=^)|(?<=,\s))(?:av|avda)\.?\s+', 'Avenida ', t, flags=re.IGNORECASE)

    # C/, C. -> Calle   (NO expandimos 'c' suelta para no romper 'interno c')
    t = re.sub(r'(?:(?<=^)|(?<=,\s))(?:c/|c\.)\s*', 'Calle ', t, flags=re.IGNORECASE)

    # --- Aplico diccionario de abreviaturas genéricas ---
    for patron, repl in ABREVIATURAS.items():
        t = re.sub(patron, repl, t, flags=re.IGNORECASE)
        # Limpieza de espacios sobrantes
        t = re.sub(r"\s{2,}", " ", t).strip()

    # --- Correcciones finas de nombres con acento ---
    for patron, repl in CORRECCIONES_NOMBRES.items():
        t = re.sub(patron, repl, t, flags=re.IGNORECASE)

    return capitalizar_es(t)

# --- NUEVO: detectar unidad (piso/depto) en segmentos después de la primera coma ---

def extraer_unidad(texto: str):
    """
    Busca patrones típicos de propiedad horizontal:
    - 1 "D"   | 1 'D'
    - piso 1 dpto D | p 1 dto D
    - dpto D | dto D | interno D
    - PB 'A'
    Devuelve (unidad_normalizada, texto_sin_unidad).
    """
    patrones = [
        # p/piso + número|pb + (opcional) indicador dpto + letra/número
        r'\b(?:piso|p)\s*(\d{1,2}|pb)\s*(?:,|\s|-)*\s*(?:dpto|dto|depto|departamento|int\.?|interno)?\s*["“\']?([A-Za-z0-9]{1,3})["”\']?(?=,|$|\s)',
        # 1 "D"   (comillas obligatorias; el boundary va DESPUÉS de la letra, no de la comilla)
        r'\b(\d{1,2}|pb)\s*["“\']\s*([A-Za-z0-9]{1,3})\s*["”\'](?=,|$|\s)',
        # dpto D / dto B / interno C
        r'\b(?:dpto|dto|depto|departamento|int\.?|interno)\s*["“\']?([A-Za-z0-9]{1,3})["”\']?(?=,|$|\s)',
        # PB "A" suelto
        r'\bpb\s*["“\']?([A-Za-z0-9]{1,3})["”\']?(?=,|$|\s)',
    ]
    for pat in patrones:
        m = re.search(pat, texto, re.IGNORECASE)
        if m:
            grupos = [g for g in m.groups() if g]
            unidad = ""
            if len(grupos) == 2:
                piso = grupos[0].upper()
                dpto = grupos[1].upper()
                piso_txt = "PB" if piso.lower() == "pb" else piso
                unidad = f"PB Dpto {dpto}" if piso_txt == "PB" else f"Piso {piso_txt} Dpto {dpto}"
            else:
                unidad = f"Dpto {grupos[0].upper()}"
            texto_sin = (texto[:m.start()] + " " +  texto[m.end():]).strip(" ,")
                        # limpiar comas/espacios sobrantes
            texto_sin = re.sub(r'\s*,\s*,+', ', ', texto_sin)
            texto_sin = re.sub(r'\s{2,}', ' ', texto_sin).strip(' ,')
            return unidad, texto_sin
    return "", texto

#------ Muestra los componentes (calle, altura, CP, etc)

def parsear_componentes(s: str):
    calle = altura = unidad = barrio = cp =  ""
    
     # --- Segmentar por coma
    parts = [p.strip() for p in s.split(",")]
    seg0 = parts[0] if parts else s  # primer segmento: "calle [altura]"
    resto = ",".join(parts[1:]) if len(parts) > 1 else ""

    # Calle + altura
    m = re.search(r"(.+?)\s+(\d{1,6})(?:\D|$)", seg0)
    if m:
        calle = m.group(1).strip(" ,.")
        altura = m.group(2).strip()
    else:
        calle = seg0.strip()
    
    # Extraer unidad del resto, para que no contamine barrio/CP
    unidad, resto = extraer_unidad(resto)
    
    # Barrio: "B° X" o "Barrio X"
    b = re.search(r"(?:barrio|b°)\s*([A-Za-zÁÉÍÓÚÑ\s]+)", s, re.IGNORECASE)
    if b:
        barrio = re.sub(r"\s+", " ", b.group(1)).strip()
    else:
        # Fallback de barrio sin prefijo (toma 2º segmento razonable)
#    if not barrio:
#        parts = [p.strip() for p in s.split(",")]
#        if len(parts) >= 2:
#            cand = parts[1].strip(" .")
        if resto:
            seg1 = resto.split(",")[0].strip(" .")
            if (not re.fullmatch(r"[A-HJ-NP-Z]\d{4}[A-Z]{3}", seg1, re.IGNORECASE)
                and not re.fullmatch(r"\d{4}", seg1)
                and seg1.lower() not in {"posadas", "misiones", "argentina"}):
                barrio = capitalizar_es(seg1)
                
     # CP/CPA — buscar primero en el último segmento (después de la última coma)
#    after_first = ",".join(parts[1:]) if len(parts) > 1 else ""
#    tail = s.split(",")[-1]
    m = re.search(r"\b([A-HJ-NP-Z]\d{4}[A-Z]{3})\b", resto, re.IGNORECASE) # Cambio 'tail' por 'after_first'
    if m:
        cp = m.group(1).upper()
    else:
        # Último 4 dígitos que NO sea la altura
        cands = [mm.group(0) for mm in re.finditer(r"\b\d{4}\b", resto)]
#        cands = [x for x in cands if x != altura]
        if cands:
            cp = cands[-1]

    return calle, altura, unidad, barrio, cp,

def reglas_basicas(calle: str, altura: str, s_normal: str):
#    """Devuelve una lista de problemas detectados."""
    problemas = []
    if not calle:
        problemas.append("Falta nombre de calle.")
    if not altura:
        problemas.append("Falta altura (número).")
    elif not re.fullmatch(r"\d{1,6}", altura):
        problemas.append("La altura debe ser numérica.")
    # Ambigüedad: "entre X y Y" sin altura
    if re.search(r"\bentre\s+.+\s+(?:y|e)\s+.+", s_normal, re.IGNORECASE) and not altura:
        problemas.append("Ambigua: indicar altura en lugar de 'entre X y Y'.")
    return problemas

def sugerir(calle: str, altura: str):
    """Próximo paso sugerido."""
    if not calle and not altura:
        return "Ingresá al menos 'Calle Altura' (ej.: 'Félix de Azara 1234')."
    if calle and not altura:
        return f"Agregá la altura para '{calle}' (ej.: '{calle} 1000')."
    if altura and not calle:
        return f"Indicá la calle para la altura {altura}."
    return f"{calle} {altura}, Posadas, Misiones"

def score(calle: str, altura: str, barrio: str, cp: str, problemas: list[str]):
    pts = 0
    # núcleo correcto (calle+altura válidas y sin error numérico)
    if calle and altura and not any(("Falta" in p or "numérica" in p) for p in problemas):
        pts += 70
    elif calle or altura:
        pts += 30  # algo de señal si falta uno
    if barrio:
        pts += 10
    if cp:
        pts += 10
    if not problemas:
        pts += 10

    return max(0, min(100, pts))
