"""App de bandeja para Windows: el mismo Servicio que en Linux en un hilo, y un icono con el
número del % dibujado con GDI. Solo biblioteca estándar."""
import ctypes
import os
import sys
import threading
import time

from . import estado, lector, presentacion, servicio
from .win32 import autoarranque, bandeja, icono

SM_CXSMICON = 49


def orden_de_arranque():
    """Lo que hay que ejecutar para volver a abrir esta app (el .exe empaquetado o el script)."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return f'"{pythonw}" "{os.path.abspath(sys.argv[0])}"'


class App:
    def __init__(self):
        config, avisos = lector.cargar_config_tolerante()
        self.intervalo = config["intervalo"]
        self.vista = None
        self.hicon = None
        self.ultimo_diseno = None
        self.bandeja = bandeja.Bandeja(self.refrescar, self.clic_izquierdo, self.menu, self.elegir)
        self.servicio = servicio.Servicio(config, avisos, notificar=self._aviso_bajo)
        threading.Thread(target=self._sondear, daemon=True).start()

    def _aviso_bajo(self, texto):
        self.bandeja.notificar("Batería baja", texto, aviso=True)

    def _sondear(self):
        while True:
            self.vista = self.servicio.ciclo()
            time.sleep(self.intervalo)

    def refrescar(self):
        v = self.vista
        diseno = presentacion.diseno_icono(v)
        if diseno != self.ultimo_diseno:
            anterior = self.hicon
            self.hicon = icono.crear_hicon(diseno, ctypes.windll.user32.GetSystemMetrics(SM_CXSMICON))
            self.ultimo_diseno = diseno
            self.bandeja.poner(self.hicon, presentacion.tooltip(v))
            icono.destruir(anterior)
        else:
            self.bandeja.poner(self.hicon, presentacion.tooltip(v))

    def clic_izquierdo(self):
        self.bandeja.notificar(*presentacion.aviso_clic(self.vista))

    def menu(self):
        return presentacion.menu_windows(self.vista, autoarranque.activado())

    def elegir(self, ident):
        if ident == presentacion.ID_AUTOARRANQUE:
            if autoarranque.activado():
                autoarranque.desactivar()
            else:
                autoarranque.activar(orden_de_arranque())
        elif ident == presentacion.ID_SALIR:
            self.bandeja.cerrar()


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)   # iconos nítidos con escalado de pantalla
    except (AttributeError, OSError):
        pass
    cerrojo = servicio.tomar_cerrojo(os.path.join(os.path.dirname(estado.ruta()), "app.lock"))
    if cerrojo is None:
        return   # ya hay una en marcha
    App().bandeja.bucle()
