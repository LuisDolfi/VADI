from django.urls import path
from .views import home, validar

urlpatterns = [ path('', home, name='home'), #<-- URL "/" llama a la vista home()
                path('validar/', validar, name='validar'),
]

