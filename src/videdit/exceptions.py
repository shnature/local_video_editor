"""Excepciones de dominio del editor de video."""


class VidEditError(Exception):
    """Error base del editor de video."""


class ProjectError(VidEditError):
    """Error al crear, cargar, validar o guardar un proyecto."""


class MediaError(VidEditError):
    """Error al inspeccionar o importar un archivo multimedia."""


class TimelineError(VidEditError):
    """Error en operaciones de la línea de tiempo o clips."""


class RenderError(VidEditError):
    """Error al compilar o ejecutar el renderizado con FFmpeg."""


class BinaryNotFoundError(VidEditError):
    """No se encontró el binario requerido (ffmpeg o ffprobe)."""
