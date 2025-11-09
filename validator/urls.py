from django.urls import path
from .views import home, validar, validar_api, prueba, diagnosticar_datos, validar_mejorado, diagnostico_estructura, diagnostico_basico, ver_datos_reales, ver_catalogo_completo


urlpatterns = [ path('', home, name='home'), #<-- URL "/" llama a la vista home()
                path('validar/', validar, name='validar'), # POST del formulario
                #path('api/validar/', validar_api, name='validar_api'),  # API JSON
                #path('api/validar/', validar_calle_json, name='validar_calle_json'),
                path("prueba/", prueba, name="prueba"),
                path('diagnostico/', diagnosticar_datos, name='diagnostico'),
                path('validar-mejorado/', validar_mejorado, name='validar_mejorado'),
                path('diagnostico-estructura/', diagnostico_estructura, name='diagnostico_estructura'),
                path('diagnostico-basico/', diagnostico_basico, name='diagnostico_basico'),
                path('datos-reales/', ver_datos_reales, name='datos_reales'),
                path('catalogo-completo/', ver_catalogo_completo, name='catalogo_completo'),
]