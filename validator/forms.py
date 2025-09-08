from django import forms

#----------------------------------------------------
#   Creo el formulario para ingresar las direcciones
#----------------------------------------------------

class DireccionForm(forms.Form):
    direccion = forms.CharField(
        max_length=300,
        label='Ingresá la dirección',
        widget=forms.TextInput(attrs={'placeholder': 'Ej: Félix de Azara 1234, B° Centro'})
    )