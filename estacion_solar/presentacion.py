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
