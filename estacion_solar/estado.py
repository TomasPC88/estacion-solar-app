"""Archivo con la última lectura ya preparada para mostrar.

Lo escribe el servicio en segundo plano y lo leen el applet de Cinnamon y el indicador
de bandeja. Va en XDG_RUNTIME_DIR (memoria, por usuario) para no gastar disco.
"""
import json
import os
import sys
import time

EDAD_MAXIMA = 60   # segundos: más viejo que esto significa que el servicio no está en marcha


def ruta():
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
    else:
        base = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache")
    return os.path.join(base, "estacion-solar", "estado.json")


def escribir(vista, destino=None):
    destino = destino or ruta()
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    tmp = destino + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(vista, f, ensure_ascii=False)
    os.replace(tmp, destino)


def leer(origen=None, ahora=None):
    """La vista guardada si es reciente; None si falta, está rota o es vieja."""
    ahora = time.time() if ahora is None else ahora
    try:
        with open(origen or ruta(), encoding="utf-8") as f:
            v = json.load(f)
        if 0 <= ahora - float(v["t"]) <= EDAD_MAXIMA:
            return v
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


UUID_APPLET = "estacion-solar@tomaspc88"


def applet_en_panel(applets_activos):
    """applets_activos: la lista org.cinnamon enabled-applets ("panel:lado:pos:uuid:id")."""
    return any(a.split(":")[3:4] == [UUID_APPLET] for a in applets_activos)
