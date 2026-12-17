"""Servicio en segundo plano: lee la estación, lleva la cuenta de Ah, avisa de batería
baja y deja la vista preparada en estado.json para el applet y el indicador.

Es el único que escribe la cuenta de Ah, y solo puede haber uno por usuario.
"""
import os
import sys
import time

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

from . import contador, estado, lector, presentacion


def tomar_cerrojo(ruta):
    """Descriptor con el cerrojo tomado, o None si otro servicio ya lo tiene."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    fd = os.open(ruta, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        if sys.platform == "win32":
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (BlockingIOError if sys.platform != "win32" else OSError):
        os.close(fd)
        return None
    return fd


class Servicio:
    def __init__(self, config, avisos, notificar=None, ruta_contador=None, ruta_vista=None):
        self.config = config
        self.avisos = list(avisos)
        self.notificar = notificar
        self.ruta_vista = ruta_vista or estado.ruta()
        self.avisador = presentacion.Avisador()
        self.ultima_hora = None
        self.contador = None
        if config["capacidad_ah"] > 0:
            self.contador = contador.Contador(
                config["capacidad_ah"], ruta_contador or contador.ruta_estado(),
                contador.V_LLENO.get(config["quimica"], contador.V_LLENO["lifepo4"]))

    def ciclo(self, medir=lector.medir, ahora=None):
        ahora = time.time() if ahora is None else ahora
        try:
            d, error = medir(self.config), None
            if self.contador:
                contador.aplicar(d, self.contador.actualizar(d, ahora))
        except lector.ErrorLectura as e:
            d, error = None, str(e)
        except Exception as e:  # un fallo inesperado no debe parar el servicio
            d, error = None, f"Error inesperado: {e}"

        if d is not None:
            self.ultima_hora = time.strftime("%H:%M:%S", time.localtime(ahora))
            hora = self.ultima_hora
            if self.avisador.debe_avisar(d["bateria_pct"]) and self.notificar:
                self.notificar(f"La batería está al {d['bateria_pct']} %.")
        else:
            hora = self.ultima_hora and f"{self.ultima_hora} (datos anteriores)"

        v = presentacion.vista(d, error, self.avisos, hora, ahora)
        try:
            estado.escribir(v, self.ruta_vista)
        except OSError:
            pass
        return v


def _notificador():
    try:
        import gi
        gi.require_version("Notify", "0.7")
        from gi.repository import Notify
    except (ImportError, ValueError):
        return None
    Notify.init("Estación solar")

    def notificar(texto):
        try:
            Notify.Notification.new("Batería baja", texto, "battery-caution").show()
        except Exception:
            pass
    return notificar


def main():
    cerrojo = tomar_cerrojo(os.path.join(os.path.dirname(estado.ruta()), "servicio.lock"))
    if cerrojo is None:
        return  # ya hay uno en marcha
    config, avisos = lector.cargar_config_tolerante()
    s = Servicio(config, avisos, notificar=_notificador())
    while True:
        s.ciclo()
        time.sleep(config["intervalo"])
