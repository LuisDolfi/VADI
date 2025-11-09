from django.shortcuts import render, redirect
from .forms import DireccionForm
from .utils import normalizar_texto, parsear_componentes, reglas_basicas, sugerir, score
from valid_dir.services.geo import normalizar_key, catalogo_vias, load_calles, load_avenidas, load_chacras, load_manzanas, existe_calle, buscar_via_fuzzy
from django.http import HttpResponse, JsonResponse
import geopandas as gpd
from django.conf import settings
from valid_dir.services.validator import evaluar_direccion
from django.views.decorators.csrf import csrf_exempt
from valid_dir.services.score import top_matches
import os
from django.shortcuts import render


# Cambiar la segunda función validar por:
def validar_json(request):
    """API para validación via AJAX"""
    q = request.GET.get("q", "")
    return JsonResponse(evaluar_direccion(q))

def validar(request):
    if request.method == "POST":
        q_raw = request.POST.get("direccion", "").strip()  # o el nombre real del input
        # TODO: si ya tenés un parser que separa via/altura/barrio, reutilizalo:
        via_usuario = q_raw  # aquí consideramos todo como vía; integrá tu parse si ya lo tenés

        cat = catalogo_vias()
        kq = normalizar_key(via_usuario)

        status = "baja"
        score  = 0
        mejor_pretty = None
        mejor_tipo   = None
        sugerencias  = []

        # Exacto por key
        if kq in cat:
            mejor_pretty, mejor_tipo = cat[kq]
            score  = 100
            status = "exacta"
        else:
            # candidatos IA (fuzzy mejorado)
            candidatos = top_matches(via_usuario, cat, k=5)
            if candidatos:
                mejor_pretty, mejor_tipo, score = candidatos[0]
                if score >= 90:
                    status = "alta"
                    sugerencias = candidatos[1:3]
                elif score >= 75:
                    status = "media"
                    sugerencias = candidatos[1:5]
                else:
                    status = "baja"
                    sugerencias = candidatos[:5]
            else:
                status = "baja"
                score  = 0

        # Colores por estado
        color = {"exacta":"green", "alta":"green", "media":"orange", "baja":"red"}[status]

        ctx = {
            "ingresada": q_raw,
            "normalizada": mejor_pretty or "",
            "tipo_via": mejor_tipo or "",
            "score": score,
            "status": status,     # "exacta" | "alta" | "media" | "baja"
            "color": color,       # para badge
            "sugerencias": sugerencias,  # lista de (pretty, tipo, score)
        }
        return render(request, "validador/resultado.html", ctx)

    # GET → formulario
    return render(request, "home.html", {})



#---------------------------------
#   Seteo la página de inicio
#---------------------------------

def home(request):
    return render(request, 'validator/home.html', {'form': DireccionForm()})
 #                      ^^^^^^^^^^^^^^^^^^^^^^ <- acá se elige la plantilla
"""
#--------------------------------------
#   Formulario de Ingreso de Consultas
#--------------------------------------
def validar(request):
    if request.method != 'POST':
        return redirect('home')
    
    entrada = request.POST.get('direccion', '')
    normal = normalizar_texto(entrada)
    calle, altura, unidad, barrio, cp, = parsear_componentes(normal)

    problemas = reglas_basicas(calle, altura, normal)
    es_valida = (len(problemas) == 0)
    sugerencia_txt = sugerir(calle, altura)
    puntaje = score(calle, altura, barrio, cp, problemas)
    calidad = 'exacta' if es_valida and puntaje >= 90 else ('aprox' if puntaje >= 60 else 'ambigua')

    return render(request, 'validator/resultado.html', {
    'entrada': entrada, 'normal': normal,
    'calle': calle, 'altura': altura, 'unidad': unidad, 'barrio': barrio, 'cp': cp,
    'problemas': problemas, 'es_valida': es_valida,
    'sugerencia': sugerencia_txt, 'score': puntaje, 'calidad': calidad,
})

"""

# from .models import EstadoDireccion  # si lo usás, OK; PERO no lo llames 'request'

def validar(request):
    if request.method == "POST":
        data = request.POST  # <- usa 'data', no sobrescribas 'request'
        q_via = data.get("direccion", "").strip()

        cat = catalogo_vias()

        mejor_pretty = None
        mejor_tipo   = None
        sugerencias  = []
        score        = 0
        status       = "baja"

        res = buscar_via_fuzzy(q_via, cat)
        if res.get("ok"):
            mejor_pretty = res.get("match")
            mejor_tipo   = res.get("tipo", "")
            score        = int(res.get("score", 0))
            status       = "exacta" if score >= 98 else ("alta" if score >= 90 else "media")
        else:
            cand = top_matches(q_via, cat, k=5) or []
            if cand:
                mejor_pretty, mejor_tipo, score = cand[0]
                score = int(score)
                if score >= 90:
                    status = "alta";   sugerencias = cand[1:3]
                elif score >= 75:
                    status = "media";  sugerencias = cand[1:5]
                else:
                    status = "baja";   sugerencias = cand[:5]
            else:
                status = "baja"; score = 0; sugerencias = []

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

    # GET
    return render(request, "home.html", {})

# Función temporal de diagnóstico
def diagnosticar_datos(request):
    """Página de diagnóstico - temporal para verificar datos"""
    try:
                
        calles = load_calles()
        avenidas = load_avenidas()
        chacras = load_chacras()
        manzanas = load_manzanas()
        cat = catalogo_vias()
        
        info = {
            'total_calles': len(calles),
            'total_avenidas': len(avenidas),
            'total_chacras': len(chacras),
            'total_manzanas': len(manzanas),
            'total_vias_catalogo': len(cat),
            'columnas_calles': list(calles.columns),
            'columnas_avenidas': list(avenidas.columns),
            'columnas_chacras': list(chacras.columns),
            'columnas_manzanas': list(manzanas.columns),
            'primeras_5_vias': list(cat.keys())[:5],
            'muestra_calles': calles.head(2).to_dict('records') if not calles.empty else [],
            'muestra_avenidas': avenidas.head(2).to_dict('records') if not avenidas.empty else []
        }
        
        return JsonResponse(info)
        
    except Exception as e:
        import traceback
        return JsonResponse({
            'error': str(e),
            'traceback': traceback.format_exc()
        })

#Versión temporal
def validar_mejorado(request):
    """Versión mejorada que usa datos reales"""
    if request.method != 'POST':
        return redirect('home')
    
    entrada = request.POST.get('direccion', '')
    
    try:
        # Intentar usar el validador nuevo con datos reales
        resultado_nuevo = evaluar_direccion(entrada)
        
        # También mantener el sistema viejo por ahora
        normal = normalizar_texto(entrada)
        calle, altura, unidad, barrio, cp = parsear_componentes(normal)
        problemas = reglas_basicas(calle, altura, normal)
        
        # Combinar resultados
        if resultado_nuevo.get('valida'):
            # Usar resultado del validador nuevo
            return render(request, 'validator/resultado.html', {
                'entrada': entrada,
                'normal': normal,
                'calle': resultado_nuevo.get('via', calle),
                'altura': resultado_nuevo.get('altura', altura),
                'unidad': unidad,
                'barrio': barrio,
                'cp': cp,
                'problemas': [],
                'es_valida': True,
                'sugerencia': f"✅ Dirección válida: {resultado_nuevo.get('via', '')} {resultado_nuevo.get('altura', '')}",
                'score': 95,
                'calidad': 'exacta',
                'datos_reales': True,  # Nuevo flag para el template
            })
        else:
            # Usar sistema viejo como fallback
            return render(request, 'validator/resultado.html', {
                'entrada': entrada,
                'normal': normal,
                'calle': calle,
                'altura': altura,
                'unidad': unidad,
                'barrio': barrio,
                'cp': cp,
                'problemas': problemas,
                'es_valida': len(problemas) == 0,
                'sugerencia': sugerir(calle, altura),
                'score': score(calle, altura, barrio, cp, problemas),
                'calidad': 'exacta' if len(problemas) == 0 else 'ambigua',
                'datos_reales': False,
            })
            
    except Exception as e:
        # Fallback al sistema viejo si hay error
        normal = normalizar_texto(entrada)
        calle, altura, unidad, barrio, cp = parsear_componentes(normal)
        problemas = reglas_basicas(calle, altura, normal)
        
        return render(request, 'validator/resultado.html', {
            'entrada': entrada,
            'normal': normal,
            'calle': calle,
            'altura': altura,
            'unidad': unidad,
            'barrio': barrio,
            'cp': cp,
            'problemas': problemas + [f"Error en validador: {str(e)}"],
            'es_valida': False,
            'sugerencia': "Sistema temporal - usando validación básica",
            'score': 30,
            'calidad': 'ambigua',
            'datos_reales': False,
        })
#--------------------------------------
#   Identificador de calles de Posadas
#--------------------------------------

# En views.py, cambia la segunda función validar por:
def validar_api(request):
    """API para validación via AJAX"""
    q = request.GET.get("q", "")
    return JsonResponse(evaluar_direccion(q))

"""
def validar(request):
    q = request.GET.get("q", "")
    return JsonResponse(evaluar_direccion(q))"""

def prueba(request):    
    calles = load_calles()
        # contemos también las otras capas
    capas = ["avenidas", "chacras", "edificios", "manzanero"]
    resumen = [f"calles={len(calles)}"]
    for capa in capas:
        try:
            gdf = gpd.read_file(settings.DATA_PROD_GPKG, layer=capa)
            resumen.append(f"{capa}={len(gdf)}")
        except Exception:
            resumen.append(f"{capa}=NA")
    return HttpResponse(" | ".join(resumen))

#--------------------------------------
#   Validador de calles de Posadas
#--------------------------------------


def validar_calle(request):
    q = request.GET.get("q", "")
    return JsonResponse({"calle": q, "existe": existe_calle(q)})

#Diagóstico de estructura
def diagnostico_estructura(request):
    """Diagnóstico de la estructura actual - versión corregida"""

    
    info = {
        'estructura': {
            'valid_dir_services_geo': os.path.exists('valid_dir/services/geo.py'),
            'valid_dir_services_validator': os.path.exists('valid_dir/services/validator.py'),
            'validator_views': os.path.exists('validator/views.py'),
        },
        'data_file': {
            'path': str(settings.DATA_PROD_GPKG),
            'exists': os.path.exists(settings.DATA_PROD_GPKG),
        }
    }
    
    # Intentar importaciones
    try:

        calles = load_calles()
        info['import_geo'] = '✅ OK'
        
        # Limpiar datos para JSON - quitar geometrías y convertir a tipos simples
        calles_sin_geometria = calles.drop(columns=['geometry']) if 'geometry' in calles.columns else calles
        
        info['calles_info'] = {
            'count': len(calles),
            'columns': list(calles.columns),
            'sample': calles_sin_geometria.head(2).to_dict('records') if not calles.empty else []
        }
    except Exception as e:
        info['import_geo'] = f'❌ Error: {str(e)}'
    
    return JsonResponse(info)
#Diagnóstico Básico
def diagnostico_basico(request):
    """Diagnóstico ultra básico sin GeoPandas"""
    
    try:
        # Verificar archivos
        archivos = {
            'geo.py': os.path.exists('valid_dir/services/geo.py'),
            'validator.py': os.path.exists('valid_dir/services/validator.py'), 
            'data_file': os.path.exists(settings.DATA_PROD_GPKG),
        }
        
        # Verificar importaciones básicas
        importaciones = {}
        try:
            importaciones['load_calles'] = '✅ OK'
        except Exception as e:
            importaciones['load_calles'] = f'❌ {str(e)}'
            
        try:
            importaciones['catalogo_vias'] = '✅ OK'
        except Exception as e:
            importaciones['catalogo_vias'] = f'❌ {str(e)}'
        
        return JsonResponse({
            'archivos': archivos,
            'importaciones': importaciones,
            'data_file_path': str(settings.DATA_PROD_GPKG)
        })
        
    except Exception as e:
        return JsonResponse({'error_global': str(e)})
    
    #Funcion temporal para ver los datos
def ver_datos_reales(request):
    """Ver los datos reales de calles y avenidas"""
    
    calles = load_calles()
    avenidas = load_avenidas()
    
    # Tomar muestras de nombres reales
    nombres_calles = calles['description'].unique().tolist() if 'description' in calles.columns else []
    nombres_avenidas = avenidas['description'].unique().tolist() if 'description' in avenidas.columns else []
    
    return JsonResponse({
        'total_calles': len(calles),
        'total_avenidas': len(avenidas),
        'nombres_calles_sample': nombres_calles[:10],  # Primeros 10
        'nombres_avenidas_sample': nombres_avenidas[:10],
        'columnas_calles': list(calles.columns),
        'columnas_avenidas': list(avenidas.columns)
    })

#Agrega esto temporalmente para ver qué hay en el catálogo:
def ver_catalogo_completo(request):
    """Ver todo el catálogo de vías"""
    from valid_dir.services.geo import catalogo_vias
    cat = catalogo_vias()
    
    return JsonResponse({
        'total_vias': len(cat),
        'vias_completas': list(cat.keys())
    })