"""Almacenamiento de PDFs en disco y metadatos en la base de datos.

El archivo se guarda en `DOCUMENTOS_DIR` con un nombre UUID; la base solo
conserva el nombre generado, el nombre original y datos de control.
"""
from __future__ import annotations

import hashlib
from datetime import date
from pathlib import Path
from uuid import uuid4

from flask import current_app

from .base import ErrorNegocio


class ErrorArchivo(ErrorNegocio):
    """Error de validación o almacenamiento de un archivo."""


def _directorio() -> Path:
    ruta = Path(current_app.config["DOCUMENTOS_DIR"])
    ruta.mkdir(parents=True, exist_ok=True)
    return ruta


def _nombre_original(archivo) -> str:
    nombre = (archivo.filename or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    nombre = "".join(c for c in nombre if c.isprintable())[:255]
    return nombre or "documento.pdf"


def guardar_pdf(archivo) -> dict | None:
    """Valida y guarda un PDF. Devuelve sus metadatos o None si no se envió."""
    if archivo is None or not getattr(archivo, "filename", ""):
        return None

    nombre_original = _nombre_original(archivo)
    if not nombre_original.lower().endswith(".pdf"):
        raise ErrorArchivo("El archivo debe tener extensión .pdf.")

    archivo.stream.seek(0)
    if archivo.stream.read(5) != b"%PDF-":
        raise ErrorArchivo("El archivo no parece un PDF válido.")
    archivo.stream.seek(0)

    maximo = int(current_app.config["MAX_PDF_BYTES"])
    directorio = _directorio()
    nombre_almacenado = f"{uuid4().hex}.pdf"
    destino = directorio / nombre_almacenado
    resumen = hashlib.sha256()
    tamano = 0

    try:
        with destino.open("wb") as salida:
            while True:
                bloque = archivo.stream.read(1024 * 1024)
                if not bloque:
                    break
                tamano += len(bloque)
                if tamano > maximo:
                    raise ErrorArchivo(
                        f"El PDF supera el máximo de {maximo // (1024 * 1024)} MB."
                    )
                resumen.update(bloque)
                salida.write(bloque)
        if tamano == 0:
            raise ErrorArchivo("El PDF está vacío.")
        return {
            "nombre_original": nombre_original,
            "nombre_almacenado": nombre_almacenado,
            "tipo_mime": "application/pdf",
            "tamano_bytes": tamano,
            "sha256": resumen.hexdigest(),
            "fecha_carga": date.today().isoformat(),
            "principal": True,
        }
    except Exception:
        destino.unlink(missing_ok=True)
        raise


def ruta_documento(documento) -> Path:
    """Devuelve la ruta física del PDF, sin permitir salir de la carpeta base."""
    base = Path(current_app.config["DOCUMENTOS_DIR"]).resolve()
    ruta = (base / documento.nombre_almacenado).resolve()
    if base not in ruta.parents:
        raise ErrorArchivo("Ruta de documento no válida.")
    return ruta


def eliminar_pdf(nombre_almacenado: str | None) -> None:
    """Elimina un PDF sustituido. No falla si ya no existe."""
    if not nombre_almacenado:
        return
    try:
        base = Path(current_app.config["DOCUMENTOS_DIR"]).resolve()
        ruta = (base / nombre_almacenado).resolve()
        if base in ruta.parents:
            ruta.unlink(missing_ok=True)
    except OSError:
        pass
