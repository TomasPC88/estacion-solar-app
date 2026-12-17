"""Reglas de presentación sin dependencia de GTK (probables por separado)."""

UMBRAL_MEDIO = 40
UMBRAL_BAJO = 20
REARME = 25


def etiqueta(d):
    if d is None:
        return "sin datos"
    prefijo = "" if d["estimacion_fiable"] else "≈"
    return f"{prefijo}{d['bateria_pct']} %"


def nivel(pct):
    if pct >= UMBRAL_MEDIO:
        return "bien"
    if pct >= UMBRAL_BAJO:
        return "medio"
    return "bajo"


class Avisador:
    """Avisa una vez al bajar del umbral; se rearma al subir hasta REARME."""

    def __init__(self):
        self._armado = True

    def debe_avisar(self, pct):
        if pct >= REARME:
            self._armado = True
            return False
        if pct < UMBRAL_BAJO and self._armado:
            self._armado = False
            return True
        return False


COLORES = {"bien": "#2ecc71", "medio": "#f39c12", "bajo": "#e74c3c", "sin": "#95a5a6"}


def nombre_icono(d):
    """Icono simbólico de batería del tema activo (se adapta al color del panel)."""
    if d is None:
        return "battery-missing-symbolic"
    nivel_icono = max(0, min(100, d["bateria_pct"])) // 10 * 10
    if d["bateria_a"] > 0:
        sufijo = "charged" if nivel_icono == 100 else "charging"
        return f"battery-level-{nivel_icono}-{sufijo}-symbolic"
    return f"battery-level-{nivel_icono}-symbolic"


def texto_error(avisos, error):
    """Avisos de configuración (permanentes) más el error de la última lectura."""
    lineas = list(avisos) + ([error] if error else [])
    return "\n".join(lineas) or None


def nota_porcentaje(d):
    """Por qué el % lleva «≈», o cadena vacía si es fiable."""
    if d["estimacion_fiable"]:
        return ""
    if d.get("metodo") == "contador":
        return "estimado hasta la primera carga completa"
    return "aproximado mientras carga"


def _num(x, decimales=1):
    return f"{x:.{decimales}f}".replace(".", ",")


def filas(d):
    """Filas del menú: (icono, título, texto)."""
    a = d["bateria_a"]
    flujo = "descargando" if a < 0 else ("cargando" if a > 0 else "en reposo")
    return [
        (nombre_icono(d), "Batería",
         f"{etiqueta(d)} · {_num(d['bateria_v'])} V · {abs(a)} A {flujo} · {abs(d['bateria_w'])} W"),
        ("weather-clear-symbolic", "Paneles", f"{_num(d['paneles_v'])} V"),
        ("ac-adapter-symbolic", "Salida", f"{_num(d['salida_v'])} V · {_num(d['salida_hz'], 2)} Hz"),
        ("power-profile-balanced-symbolic", "Consumo", f"{d['consumo_w']} W ({d['consumo_pct']} %)"),
        ("dialog-information-symbolic", "Estado", d["estado"]),
        ("xsi-temperature-symbolic", "Temperatura", f"{d['temperatura_c']} °C"),
    ]


def resumen(d):
    """Tres líneas cortas para el desklet del escritorio."""
    a = d["bateria_a"]
    flujo = "descargando" if a < 0 else ("cargando" if a > 0 else "en reposo")
    estado = d["estado"][:1].upper() + d["estado"][1:]
    return [
        f"{_num(d['bateria_v'])} V · {abs(a)} A {flujo}",
        f"Consumo {d['consumo_w']} W · Paneles {_num(d['paneles_v'])} V",
        f"{estado} · {d['temperatura_c']} °C",
    ]


def vista(d, error, avisos, hora, t):
    """Todo lo que necesita quien muestra los datos (applet, indicador), ya preparado."""
    return {
        "t": t,
        "hora": hora,
        "etiqueta": etiqueta(d),
        "icono": nombre_icono(d),
        "nivel": nivel(d["bateria_pct"]) if d else "sin",
        "nota": nota_porcentaje(d) if d else "",
        "filas": filas(d) if d else [],
        "resumen": resumen(d) if d else [],
        "pct": d["bateria_pct"] if d else None,
        "error": texto_error(avisos, error),
        "datos": d,
    }


def diseno_icono(v):
    """Qué dibujar en el icono de Windows: fondo del color del nivel y el número en blanco."""
    if not v or v.get("pct") is None:
        return {"fondo": COLORES["sin"], "texto": "?", "letra": 0.68}
    pct = max(0, min(100, v["pct"]))
    return {"fondo": COLORES[v["nivel"]], "texto": str(pct), "letra": 0.68 if pct < 100 else 0.5}


ID_AUTOARRANQUE = 1
ID_SALIR = 2


def menu_windows(v, autoarranque):
    """[(id, texto, estilo)] con estilo «gris», «marcado», «separador» o «»."""
    m = []
    filas_ = v["filas"] if v else []
    if filas_:
        m += [(None, f"{titulo}: {texto}", "gris") for _, titulo, texto in filas_]
    else:
        m.append((None, "Sin datos de la estación", "gris"))
    if v and v.get("nota"):
        m.append((None, f"≈ {v['nota']}", "gris"))
    if v and v.get("error"):
        m += [(None, linea, "gris") for linea in v["error"].split("\n")]
    if v and v.get("hora"):
        m.append((None, f"Última lectura: {v['hora']}", "gris"))
    m += [(None, "", "separador"),
          (ID_AUTOARRANQUE, "Iniciar con Windows", "marcado" if autoarranque else ""),
          (ID_SALIR, "Salir", "")]
    return m


def tooltip(v):
    """Texto al pasar el ratón (Windows admite como mucho 127 caracteres)."""
    if not v or not v.get("resumen"):
        texto = f"Estación solar: {v['etiqueta'] if v else 'sin datos'}"
    else:
        texto = f"Estación solar: {v['etiqueta']} · {v['resumen'][0]}"
    return texto[:127]


def aviso_clic(v):
    """(título, cuerpo) de la notificación al hacer clic izquierdo en el icono."""
    if not v or not v.get("resumen"):
        return "Estación solar", (v or {}).get("error") or "Sin datos de la estación"
    return f"Estación solar {v['etiqueta']}", "\n".join(v["resumen"])


def vista_vigente(v, ahora, intervalo):
    """La vista si es reciente (menos de 3 intervalos); None si el sondeo se ha atascado."""
    if v is None or ahora - v["t"] > 3 * intervalo:
        return None
    return v
