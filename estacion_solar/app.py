"""Indicador de bandeja: % de batería junto al reloj y ventana con todos los datos."""
import os
import threading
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

try:
    gi.require_version("Notify", "0.7")
    from gi.repository import Notify  # noqa: E402
except (ValueError, ImportError):
    Notify = None

from . import contador, lector, presentacion  # noqa: E402

FILAS = [
    ("bateria", "Batería"),
    ("paneles", "Paneles"),
    ("salida", "Salida"),
    ("consumo", "Consumo"),
    ("estado", "Estado"),
    ("temperatura", "Temperatura"),
    ("hora", "Última lectura"),
]


def textos(d):
    a = d["bateria_a"]
    flujo = "descargando" if a < 0 else ("cargando" if a > 0 else "en reposo")
    nota = presentacion.nota_porcentaje(d)
    aprox = f" ({nota})" if nota else ""
    return {
        "bateria": f"{d['bateria_pct']} %{aprox}\n{d['bateria_v']:.1f} V · {abs(a)} A {flujo} · {abs(d['bateria_w'])} W",
        "paneles": f"{d['paneles_v']:.1f} V",
        "salida": f"{d['salida_v']:.1f} V · {d['salida_hz']:.2f} Hz",
        "consumo": f"{d['consumo_w']} W ({d['consumo_pct']} %)",
        "estado": d["estado"],
        "temperatura": f"{d['temperatura_c']} °C",
    }


class Ventana(Gtk.Window):
    def __init__(self):
        super().__init__(title="Estación solar")
        self.set_default_size(340, -1)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.MOUSE)
        self.connect("delete-event", lambda *_: self.hide() or True)

        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=16)
        self.grande = Gtk.Label(xalign=0)
        self.grande.set_markup("<span size='xx-large' weight='bold'>—</span>")
        caja.pack_start(self.grande, False, False, 0)

        rejilla = Gtk.Grid(column_spacing=16, row_spacing=8)
        self.valores = {}
        for i, (clave, titulo) in enumerate(FILAS):
            t = Gtk.Label(label=titulo, xalign=0, yalign=0)
            t.get_style_context().add_class("dim-label")
            v = Gtk.Label(label="—", xalign=0)
            rejilla.attach(t, 0, i, 1, 1)
            rejilla.attach(v, 1, i, 1, 1)
            self.valores[clave] = v
        caja.pack_start(rejilla, False, False, 0)

        self.error = Gtk.Label(xalign=0, wrap=True, max_width_chars=40)
        self.error.set_no_show_all(True)
        caja.pack_start(self.error, False, False, 0)
        self.add(caja)

    def actualizar(self, d, error, hora):
        if d is not None:
            color = presentacion.COLORES[presentacion.nivel(d["bateria_pct"])]
            self.grande.set_markup(
                f"<span size='xx-large' weight='bold' foreground='{color}'>"
                f"{GLib.markup_escape_text(presentacion.etiqueta(d))}</span>")
            for clave, texto in textos(d).items():
                self.valores[clave].set_text(texto)
        if hora:
            self.valores["hora"].set_text(hora)
        if error:
            self.error.set_markup(f"<span foreground='{presentacion.COLORES['bajo']}'>"
                                  f"{GLib.markup_escape_text(error)}</span>")
            self.error.show()
        else:
            self.error.hide()


class BandejaXApp:
    def __init__(self, menu, al_clic):
        self.icono = XApp.StatusIcon()
        self.icono.set_name("estacion-solar")
        self.icono.set_secondary_menu(menu)
        self.icono.connect("activate", lambda _i, boton, _t: boton == 1 and al_clic())
        self.poner("battery-missing-symbolic", "…")

    def poner(self, nombre, texto):
        self.icono.set_icon_name(nombre)
        self.icono.set_label(texto)
        self.icono.set_tooltip_text(f"Estación solar: {texto}")
        self.icono.set_visible(True)


class BandejaAppIndicator:
    def __init__(self, menu, detalles):
        self.ind = AppIndicator.Indicator.new(
            "estacion-solar", "battery-missing-symbolic",
            AppIndicator.IndicatorCategory.HARDWARE)
        self.ind.set_status(AppIndicator.IndicatorStatus.ACTIVE)
        self.ind.set_title("Estación solar")
        self.ind.set_menu(menu)
        self.ind.set_secondary_activate_target(detalles)
        self.poner("battery-missing-symbolic", "…")

    def poner(self, nombre, texto):
        self.ind.set_icon_full(nombre, texto)
        self.ind.set_label(texto, "≈100 %")


def crear_bandeja(menu, detalles, al_clic):
    escritorio = os.environ.get("XDG_CURRENT_DESKTOP", "")
    if XApp and ("Cinnamon" in escritorio or not AppIndicator):
        return BandejaXApp(menu, al_clic)
    if AppIndicator:
        return BandejaAppIndicator(menu, detalles)
    raise SystemExit("Falta una bandeja compatible: instala gir1.2-ayatanaappindicator3-0.1")


class Indicador:
    def __init__(self, config, salir, avisos=()):
        self.config = config
        self.contador = None
        if config["capacidad_ah"] > 0:
            self.contador = contador.Contador(
                config["capacidad_ah"], contador.ruta_estado(),
                contador.V_LLENO.get(config["quimica"], contador.V_LLENO["lifepo4"]))
        self.avisos = list(avisos)
        self.ultimo = None
        self.ultima_hora = None
        self.avisador = presentacion.Avisador()
        self.ventana = Ventana()

        menu = Gtk.Menu()
        self.resumen = Gtk.MenuItem(label="Leyendo la estación…", sensitive=False)
        detalles = Gtk.MenuItem(label="Ver detalles")
        detalles.connect("activate", lambda *_: self.mostrar())
        salir_app = salir
        salir = Gtk.MenuItem(label="Salir")
        salir.connect("activate", lambda *_: salir_app())
        for item in (self.resumen, Gtk.SeparatorMenuItem(), detalles, salir):
            menu.append(item)
        menu.show_all()
        self.bandeja = crear_bandeja(menu, detalles, self.mostrar)

        if Notify:
            Notify.init("Estación solar")
        threading.Thread(target=self._sondear, daemon=True).start()

    def mostrar(self):
        self.ventana.show_all()
        self.ventana.present()

    def _sondear(self):
        while True:
            try:
                d, error = lector.medir(self.config), None
                if self.contador:
                    contador.aplicar(d, self.contador.actualizar(d))
            except lector.ErrorLectura as e:
                d, error = None, str(e)
            except Exception as e:  # que un fallo inesperado no mate el sondeo
                d, error = None, f"Error inesperado: {e}"
            GLib.idle_add(self._aplicar, d, error)
            time.sleep(self.config["intervalo"])

    def _aplicar(self, d, error):
        if d is not None:
            self.ultimo = d
            self.ultima_hora = time.strftime("%H:%M:%S")
        self.bandeja.poner(presentacion.nombre_icono(d), presentacion.etiqueta(d))
        if d is not None:
            self.resumen.set_label(f"Batería {presentacion.etiqueta(d)} · {d['bateria_v']:.1f} V · "
                                   f"consumo {d['consumo_w']} W")
            if self.avisador.debe_avisar(d["bateria_pct"]) and Notify:
                Notify.Notification.new(
                    "Batería baja", f"La batería está al {d['bateria_pct']} %.",
                    "battery-caution").show()
        else:
            self.resumen.set_label(error)
        error = presentacion.texto_error(self.avisos, error)
        if error and d is not None:
            self.resumen.set_label(self.resumen.get_label() + " · revisa la configuración")
        hora = self.ultima_hora and (self.ultima_hora if d is not None
                                     else f"{self.ultima_hora} (datos anteriores)")
        self.ventana.actualizar(self.ultimo if d is not None else None, error, hora)
        return False


class Aplicacion(Gtk.Application):
    """Una sola instancia: abrirla otra vez muestra la ventana de la que ya está en marcha."""

    def __init__(self):
        super().__init__(application_id="io.github.tomaspc88.EstacionSolar",
                         flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.indicador = None

    def do_activate(self):
        if self.indicador is None:
            config, avisos = lector.cargar_config_tolerante()
            self.indicador = Indicador(config, self.quit, avisos)
            self.add_window(self.indicador.ventana)
            self.hold()
        else:
            self.indicador.mostrar()


def main():
    Aplicacion().run(None)
