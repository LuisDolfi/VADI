from django.shortcuts import render, redirect
from .forms import DireccionForm
from .utils import normalizar_texto, parsear_componentes # <--Importo la Normalización hecha

#---------------------------------
#   Seteo la página de inicio
#---------------------------------

def home(request):
    return render(request, 'validator/home.html', {'form': DireccionForm()})
 #                      ^^^^^^^^^^^^^^^^^^^^^^ <- acá se elige la plantilla

#--------------------------------------
#   Formulario de Ingreso de Consultas
#--------------------------------------
def validar(request):
    if request.method != 'POST':
        return redirect('home')
    entrada = request.POST.get('direccion', '')
    normal = normalizar_texto(entrada)
    calle, altura, barrio, cp = parsear_componentes(normal)
    return render(request, 'validator/resultado.html', {
    'entrada': entrada, 'normal': normal,
    'calle': calle, 'altura': altura, 'barrio': barrio, 'cp': cp
})
