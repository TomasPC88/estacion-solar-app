// Applet de Cinnamon de la estación solar. Solo muestra lo que el servicio
// estacion-solar-servicio deja preparado en estado.json; si no está en marcha, lo arranca.
const Applet = imports.ui.applet;
const PopupMenu = imports.ui.popupMenu;
const Mainloop = imports.mainloop;
const Util = imports.misc.util;
const GLib = imports.gi.GLib;
const St = imports.gi.St;

const REFRESCO = 2;              // segundos
const EDAD_MAXIMA = 60;          // como estado.EDAD_MAXIMA en Python
const REINTENTO_SERVICIO = 30;   // segundos entre intentos de arrancar el servicio

function rutaEstado() {
    let base = GLib.getenv("XDG_RUNTIME_DIR") || GLib.build_filenamev([GLib.get_home_dir(), ".cache"]);
    return GLib.build_filenamev([base, "estacion-solar", "estado.json"]);
}

function leerEstado() {
    try {
        let [ok, bytes] = GLib.file_get_contents(rutaEstado());
        if (!ok) return null;
        let v = JSON.parse(new TextDecoder("utf-8").decode(bytes));
        let edad = Date.now() / 1000 - v.t;
        return (edad >= 0 && edad <= EDAD_MAXIMA) ? v : null;
    } catch (e) {
        return null;
    }
}

// Fila como las del applet de energía: icono, título y debajo el valor en gris.
class Fila extends PopupMenu.PopupBaseMenuItem {
    constructor() {
        super({ reactive: false });
        let caja = new St.BoxLayout({ style_class: "popup-device-menu-item" });
        let vertical = new St.BoxLayout({ style_class: "popup-device-menu-item", vertical: true });
        this.icono = new St.Icon({ icon_type: St.IconType.SYMBOLIC, icon_size: 16 });
        this.titulo = new St.Label({ text: "" });
        this.valor = new St.Label({ text: "", style_class: "popup-inactive-menu-item" });
        caja.add_actor(this.icono);
        caja.add_actor(this.titulo);
        vertical.add_actor(caja);
        vertical.add_actor(this.valor);
        this.addActor(vertical);
    }

    poner(icono, titulo, valor) {
        this.icono.icon_name = icono;
        this.titulo.text = titulo;
        this.valor.text = valor;
        this.valor.visible = valor !== "";
    }
}

class EstacionSolarApplet extends Applet.TextIconApplet {
    constructor(metadata, orientation, panelHeight, instanceId) {
        super(orientation, panelHeight, instanceId);
        this.setAllowedLayout(Applet.AllowedLayout.BOTH);
        this.set_applet_icon_symbolic_name("battery-missing-symbolic");
        this.set_applet_label("…");
        this.set_applet_tooltip("Estación solar");

        this.menuManager = new PopupMenu.PopupMenuManager(this);
        this.menu = new Applet.AppletPopupMenu(this, orientation);
        this.menuManager.addMenu(this.menu);

        this.filas = [];
        for (let i = 0; i < 6; i++) {
            let f = new Fila();
            this.filas.push(f);
            this.menu.addMenuItem(f);
        }
        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this.aviso = new Fila();
        this.menu.addMenuItem(this.aviso);
        this.hora = new Fila();
        this.menu.addMenuItem(this.hora);

        this.ultimoArranque = 0;
        this._refrescar();
        this._temporizador = Mainloop.timeout_add_seconds(REFRESCO, () => { this._refrescar(); return true; });
    }

    _refrescar() {
        let v = leerEstado();
        let ahora = Date.now() / 1000;
        if (!v && ahora - this.ultimoArranque > REINTENTO_SERVICIO) {
            this.ultimoArranque = ahora;
            try { Util.spawnCommandLine("estacion-solar-servicio"); } catch (e) { global.logError(e); }
        }

        this.set_applet_icon_symbolic_name(v ? v.icono : "battery-missing-symbolic");
        this.set_applet_label(v ? v.etiqueta : "sin datos");
        this.set_applet_tooltip("Estación solar: " + (v ? v.etiqueta : "sin datos"));

        let filas = v ? v.filas : [];
        this.filas.forEach((f, i) => {
            if (i < filas.length) {
                f.poner(filas[i][0], filas[i][1], filas[i][2]);
                f.actor.show();
            } else {
                f.actor.hide();
            }
        });

        let partes = [];
        if (v && v.nota) partes.push("≈ " + v.nota);
        if (v && v.error) partes.push(v.error);
        if (!v) partes.push("El servicio de la estación no responde; intentando arrancarlo…");
        if (partes.length) {
            this.aviso.poner("dialog-warning-symbolic", "Aviso", partes.join("\n"));
            this.aviso.actor.show();
        } else {
            this.aviso.actor.hide();
        }

        if (v && v.hora) {
            this.hora.poner("document-open-recent-symbolic", "Última lectura", v.hora);
            this.hora.actor.show();
        } else {
            this.hora.actor.hide();
        }
    }

    on_applet_clicked() {
        this.menu.toggle();
    }

    on_applet_removed_from_panel() {
        if (this._temporizador) Mainloop.source_remove(this._temporizador);
    }
}

function main(metadata, orientation, panelHeight, instanceId) {
    return new EstacionSolarApplet(metadata, orientation, panelHeight, instanceId);
}
