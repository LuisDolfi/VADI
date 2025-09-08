# Validador de Direcciones (Posadas) — MVP

Módulo que normaliza, valida y sugiere correcciones de direcciones. Demo para el parcial.

## Requisitos
- Python 3.10+
- Django 5.2.6

## Cómo correr
```bash
python -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
