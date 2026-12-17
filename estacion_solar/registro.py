"""Registro de errores inesperados, para poder diagnosticar sin consola (Windows)."""
import datetime
import os
import sys
import traceback


def ruta():
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
    else:
        base = os.environ.get("XDG_STATE_HOME", os.path.expanduser("~/.local/state"))
    return os.path.join(base, "estacion-solar", "errores.log")


def anotar(error, destino=None, maximo=100_000):
    """Añade el error con su traza. Si el archivo pasa de `maximo` bytes, empieza de nuevo.
    Nunca lanza: registrar un error no debe provocar otro."""
    try:
        destino = destino or ruta()
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        modo = "w" if os.path.exists(destino) and os.path.getsize(destino) > maximo else "a"
        texto = "".join(traceback.format_exception(type(error), error, error.__traceback__))
        with open(destino, modo, encoding="utf-8") as f:
            f.write(f"--- {datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n{texto}")
    except Exception:
        pass
