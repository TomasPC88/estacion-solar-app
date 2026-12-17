"""Indicador de bandeja (para escritorios sin el applet de Cinnamon).

Solo muestra lo que deja el servicio en estado.json: el % junto al icono y un menú con
todos los datos. Si el servicio no está en marcha, lo arranca. Si el applet de Cinnamon
está en el panel, se oculta para no mostrar dos baterías.
"""
import os
import subprocess
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

try:  # Cinnamon / Linux Mint: muestra el texto junto al icono
    gi.require_version("XApp", "1.0")
    from gi.repository import XApp  # noqa: E402
except (ValueError, ImportError):
    XApp = None

try:  # GNOME, KDE, XFCE...
    gi.require_version("AyatanaAppIndicator3", "0.1")
    from gi.repository import AyatanaAppIndicator3 as AppIndicator  # noqa: E402
except (ValueError, ImportError):
    AppIndicator = None

from . import estado  # noqa: E402

REFRESCO = 2              # segundos entre lecturas de estado.json
REINTENTO_SERVICIO = 30   # segundos entre intentos de arrancar el servicio


def arrancar_servicio():
    junto = os.path.join(os.path.dirname(os.path.realpath(sys.argv[0])), "estacion-solar-servicio")
    orden = [junto] if os.path.exists(junto) else ["estacion-solar-servicio"]
    try:
        subprocess.Popen(orden, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def applet_activo():
    fuente = Gio.SettingsSchemaSource.get_default()
    if not fuente or not fuente.lookup("org.cinnamon", True):
        return False
    return estado.applet_en_panel(Gio.Settings.new("org.cinnamon").get_strv("enabled-applets"))


class Menu:
    """Menú con una fila por dato, del estilo de los demás menús de la bandeja."""

    def __init__(self, al_salir):
        self.menu = Gtk.Menu()
        self.filas = []
        for _ in range(6):
            item, icono, texto = self._fila()
            self.filas.append((item, icono, texto))
        self.hora = Gtk.MenuItem(label="", sensitive=False)
        self.error = Gtk.MenuItem(label="")
        self.error.get_child().set_line_wrap(True)
        self.error.get_child().set_max_width_chars(48)
        salir = Gtk.MenuItem(label="Ocultar este icono")
        salir.connect("activate", lambda *_: al_salir())
        for w in [f[0] for f in self.filas] + [Gtk.SeparatorMenuItem(), self.hora, self.error,
                                               Gtk.SeparatorMenuItem(), salir]:
            self.menu.append(w)
        self.menu.show_all()

    @staticmethod
    def _fila():
        item = Gtk.MenuItem()
        caja = Gtk.Box(spacing=10)
        icono = Gtk.Image()
        texto = Gtk.Label(xalign=0)
        caja.pack_start(icono, False, False, 0)
        caja.pack_start(texto, True, True, 0)
        item.add(caja)
        return item, icono, texto

    def poner(self, v):
        filas = v["filas"] if v else []
        for i, (item, icono, texto) in enumerate(self.filas):
            if i < len(filas):
                nombre, titulo, valor = filas[i]
                icono.set_from_icon_name(nombre, Gtk.IconSize.MENU)
                texto.set_markup(f"<b>{GLib.markup_escape_text(titulo)}</b>  "
                                 f"{GLib.markup_escape_text(valor)}")
                item.show()
            else:
                item.hide()
        nota = v and v.get("nota")
        self.hora.set_label(("Última lectura: " + v["hora"]) if v and v.get("hora") else
                            "Esperando al servicio de la estación…")
        error = (v or {}).get("error") or (None if v else "El servicio de la estación no responde")
        texto_error = "\n".join(x for x in (nota and f"≈ {nota}", error) if x)
        self.error.set_label(texto_error)
        self.error.set_visible(bool(texto_error))


class BandejaXApp:
    def __init__(self, menu):
        self.icono = XApp.StatusIcon()
        self.icono.set_name("estacion-solar")
        self.icono.set_primary_menu(menu)
        self.icono.set_secondary_menu(menu)

    def poner(self, icono, texto, visible):
        self.icono.set_icon_name(icono)
        self.icono.set_label(texto)
        self.icono.set_tooltip_text(f"Estación solar: {texto}")
        self.icono.set_visible(visible)


class BandejaAppIndicator:
    def __init__(self, menu):
        self.ind = AppIndicator.Indicator.new(
            "estacion-solar", "battery-missing-symbolic", AppIndicator.IndicatorCategory.HARDWARE)
        self.ind.set_title("Estación solar")
        self.ind.set_menu(menu)

    def poner(self, icono, texto, visible):
        self.ind.set_icon_full(icono, texto)
        self.ind.set_label(texto, "≈100 %")
        self.ind.set_status(AppIndicator.IndicatorStatus.ACTIVE if visible
                            else AppIndicator.IndicatorStatus.PASSIVE)


def crear_bandeja(menu):
    escritorio = os.environ.get("XDG_CURRENT_DESKTOP", "")
    if XApp and ("Cinnamon" in escritorio or not AppIndicator):
        return BandejaXApp(menu)
    if AppIndicator:
        return BandejaAppIndicator(menu)
    raise SystemExit("Falta una bandeja compatible: instala gir1.2-ayatanaappindicator3-0.1")


class Indicador:
    def __init__(self, salir):
        self.menu = Menu(salir)
        self.bandeja = crear_bandeja(self.menu.menu)
        self.ultimo_arranque = 0.0
        self._refrescar()
        GLib.timeout_add_seconds(REFRESCO, self._refrescar)

    def _refrescar(self):
        v = estado.leer()
        if v is None and time.monotonic() - self.ultimo_arranque > REINTENTO_SERVICIO:
            self.ultimo_arranque = time.monotonic()
            arrancar_servicio()
        self.menu.poner(v)
        self.bandeja.poner(v["icono"] if v else "battery-missing-symbolic",
                           v["etiqueta"] if v else "sin datos", not applet_activo())
        return True


class Aplicacion(Gtk.Application):
    """Una sola instancia por sesión."""

    def __init__(self):
        super().__init__(application_id="io.github.tomaspc88.EstacionSolar",
                         flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.indicador = None

    def do_activate(self):
        if self.indicador is None:
            self.indicador = Indicador(self.quit)
            self.hold()


def main():
    Aplicacion().run(None)
