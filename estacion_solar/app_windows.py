"""App de bandeja para Windows: el mismo Servicio que en Linux en un hilo, y un icono con el
número del % dibujado con GDI. Solo biblioteca estándar."""
import ctypes
import os
import sys
import threading
import time

from . import estado, lector, presentacion, registro, servicio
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
            try:
                self.vista = self.servicio.ciclo()
            except Exception as e:   # Servicio ya captura casi todo; esto es la última red
                registro.anotar(e)
            time.sleep(self.intervalo)

    def _vista(self):
        """La última vista, o None si el sondeo lleva demasiado sin actualizarla."""
        return presentacion.vista_vigente(self.vista, time.time(), self.intervalo)

    def refrescar(self):
        v = self._vista()
        tip = presentacion.tooltip(v) if v or self.vista is None else "Estación solar: sin datos recientes"
        diseno = presentacion.diseno_icono(v)
        if diseno != self.ultimo_diseno or self.hicon is None:
            try:
                nuevo = icono.crear_hicon(diseno, ctypes.windll.user32.GetSystemMetrics(SM_CXSMICON))
            except OSError as e:
                registro.anotar(e)   # se queda el icono anterior
                nuevo = None
            if nuevo:
                anterior, self.hicon, self.ultimo_diseno = self.hicon, nuevo, diseno
                self.bandeja.poner(self.hicon, tip)
                icono.destruir(anterior)
                return
        self.bandeja.poner(self.hicon, tip)

    def clic_izquierdo(self):
        self.bandeja.notificar(*presentacion.aviso_clic(self._vista()))

    def menu(self):
        return presentacion.menu_windows(self._vista(), autoarranque.activado())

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
