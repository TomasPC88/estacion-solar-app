// Desklet de la estación solar: % grande, barra de color y tres líneas de resumen.
// Solo muestra lo que el servicio estacion-solar-servicio deja en estado.json.
const Desklet = imports.ui.desklet;
const Mainloop = imports.mainloop;
const Util = imports.misc.util;
const GLib = imports.gi.GLib;
const St = imports.gi.St;

const REFRESCO = 2;
const EDAD_MAXIMA = 60;
const REINTENTO_SERVICIO = 30;
const ANCHO_BARRA = 230;
const COLORES = { bien: "#2ecc71", medio: "#f39c12", bajo: "#e74c3c", sin: "#95a5a6" };

function leerEstado() {
    try {
        let base = GLib.getenv("XDG_RUNTIME_DIR") || GLib.build_filenamev([GLib.get_home_dir(), ".cache"]);
        let [ok, bytes] = GLib.file_get_contents(GLib.build_filenamev([base, "estacion-solar", "estado.json"]));
        if (!ok) return null;
        let v = JSON.parse(new TextDecoder("utf-8").decode(bytes));
        let edad = Date.now() / 1000 - v.t;
        return (edad >= 0 && edad <= EDAD_MAXIMA) ? v : null;
    } catch (e) {
        return null;
    }
}

class EstacionSolarDesklet extends Desklet.Desklet {
    constructor(metadata, deskletId) {
        super(metadata, deskletId);
        this.setHeader("Estación solar");

        let caja = new St.BoxLayout({ vertical: true, style_class: "estacion-desklet" });
        caja.add_actor(new St.Label({ text: "ESTACIÓN SOLAR", style_class: "estacion-titulo" }));

        let cabecera = new St.BoxLayout({ style_class: "estacion-cabecera" });
        this.icono = new St.Icon({ icon_type: St.IconType.SYMBOLIC, icon_size: 40,
                                   icon_name: "battery-missing-symbolic" });
        this.pct = new St.Label({ text: "…", style_class: "estacion-pct" });
        cabecera.add_actor(this.icono);
        cabecera.add_actor(this.pct);
        caja.add_actor(cabecera);

        let fondo = new St.BoxLayout({ style_class: "estacion-barra-fondo", width: ANCHO_BARRA });
        this.barra = new St.Bin({ style_class: "estacion-barra" });
        fondo.add_actor(this.barra);
        caja.add_actor(fondo);

        this.lineas = [];
        for (let i = 0; i < 3; i++) {
            let l = new St.Label({ text: "", style_class: "estacion-linea" });
            this.lineas.push(l);
            caja.add_actor(l);
        }
        this.pie = new St.Label({ text: "", style_class: "estacion-pie" });
        caja.add_actor(this.pie);

        this.setContent(caja);
        this.ultimoArranque = 0;
    }

    on_desklet_added_to_desktop() {
        this._refrescar();
        this._temporizador = Mainloop.timeout_add_seconds(REFRESCO, () => { this._refrescar(); return true; });
    }

    on_desklet_removed() {
        if (this._temporizador) Mainloop.source_remove(this._temporizador);
    }

    _refrescar() {
        let v = leerEstado();
        let ahora = Date.now() / 1000;
        if (!v && ahora - this.ultimoArranque > REINTENTO_SERVICIO) {
            this.ultimoArranque = ahora;
            try { Util.spawnCommandLine("estacion-solar-servicio"); } catch (e) { global.logError(e); }
        }

        let color = COLORES[v ? v.nivel : "sin"] || COLORES.sin;
        this.icono.icon_name = v ? v.icono : "battery-missing-symbolic";
        this.pct.text = v ? v.etiqueta : "sin datos";
        this.pct.style = "color: " + color + ";";

        let pct = (v && v.pct !== null) ? Math.max(0, Math.min(100, v.pct)) : 0;
        this.barra.width = Math.round(ANCHO_BARRA * pct / 100);
        this.barra.style = "background-color: " + color + ";";

        let lineas = v ? v.resumen : [];
        this.lineas.forEach((l, i) => { l.text = lineas[i] || ""; l.visible = !!lineas[i]; });

        let pie = [];
        if (v && v.hora) pie.push("Última lectura " + v.hora);
        if (v && v.nota) pie.push("≈ " + v.nota);
        if (v && v.error) pie.push(v.error);
        if (!v) pie.push("El servicio no responde; intentando arrancarlo…");
        this.pie.text = pie.join("\n");
    }
}

function main(metadata, deskletId) {
    return new EstacionSolarDesklet(metadata, deskletId);
}
