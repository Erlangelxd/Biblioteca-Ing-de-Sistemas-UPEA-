"""Punto de entrada WSGI para producción (Render, PythonAnywhere, gunicorn...).

Render ejecuta:  gunicorn wsgi:application
PythonAnywhere: en el archivo WSGI de la pestaña Web, importar:
    from wsgi import application
"""
import os

from app import create_app

# Producción por defecto; `python run.py` sigue usando desarrollo.
application = create_app(os.environ.get("APP_ENV", "production"))
