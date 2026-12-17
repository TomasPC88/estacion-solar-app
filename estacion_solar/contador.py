"""Cuenta de amperios-hora: el % sale de la energía que entra y sale de la batería,
no del voltaje (que en LiFePO4 es casi plano y salta con el consumo).

- Arranca desde la estimación por voltaje («no calibrado»).
- Se pone a 100 % al terminar una carga: voltaje alto con corriente de carga pequeña.
- Si pasa demasiado tiempo sin lecturas, no sabe qué ocurrió y vuelve al voltaje.
- Guarda su estado en disco para sobrevivir a reinicios cortos.
"""
import json
import os
import sys
import time

V_LLENO = {"lifepo4": 3.45, "plomo": 2.35}   # voltios por celda al terminar la carga
CORRIENTE_COLA = 0.05       # fracción de la capacidad: fin de carga por debajo de esto
CORRIENTE_MAXIMA = 2.0      # en «C»: más que esto es una lectura errónea, no se cuenta
HUECO_MAXIMO = 10 * 60      # segundos sin lecturas a partir de los que se pierde la cuenta


def ruta_estado():
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
    else:
        base = os.environ.get("XDG_STATE_HOME", os.path.expanduser("~/.local/state"))
    return os.path.join(base, "estacion-solar", "contador.json")


def aplicar(d, resultado):
    """Sustituye en la lectura el % por voltaje por el del contador."""
    d.setdefault("bateria_pct_voltaje", d["bateria_pct"])
    d["bateria_pct"] = resultado["pct"]
    d["estimacion_fiable"] = resultado["calibrado"]
    d["metodo"] = "contador"
    return d


class Contador:
    def __init__(self, capacidad_ah, ruta_estado, v_lleno_celda=V_LLENO["lifepo4"]):
        self.capacidad = float(capacidad_ah)
        self.v_lleno_celda = v_lleno_celda
        self.ruta = ruta_estado
        self.ah = None
        self.calibrado = False
        self.t = None
        self._cargar()

    # --- estado en disco -------------------------------------------------
    @staticmethod
    def _leer_archivo(ruta, capacidad):
        try:
            with open(ruta) as f:
                e = json.load(f)
            if float(e["capacidad"]) != float(capacidad):
                return None
            return float(e["ah"]), bool(e["calibrado"]), float(e["t"])
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _cargar(self):
        e = self._leer_archivo(self.ruta, self.capacidad)
        if e:
            self.ah, self.calibrado, self.t = e

    def _guardar(self):
        os.makedirs(os.path.dirname(self.ruta) or ".", exist_ok=True)
        tmp = self.ruta + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"capacidad": self.capacidad, "ah": self.ah,
                       "calibrado": self.calibrado, "t": self.t}, f)
        os.replace(tmp, self.ruta)

    @classmethod
    def leer_guardado(cls, ruta, capacidad_ah, ahora=None):
        """Para quien solo consulta (la terminal): el % guardado si es reciente, o None."""
        ahora = time.time() if ahora is None else ahora
        e = cls._leer_archivo(ruta, capacidad_ah)
        if not e or not 0 <= ahora - e[2] <= HUECO_MAXIMO:
            return None
        return {"pct": round(100 * e[0] / float(capacidad_ah)), "calibrado": e[1]}

    # --- cuenta ----------------------------------------------------------
    def actualizar(self, d, ahora=None):
        ahora = time.time() if ahora is None else ahora
        corriente = d["bateria_a_fina"]          # + carga, − descarga
        dt = None if self.t is None else ahora - self.t

        if self.ah is None or dt is None or dt > HUECO_MAXIMO:
            self.ah = self.capacidad * d["bateria_pct"] / 100
            self.calibrado = False
        elif dt > 0 and abs(corriente) <= CORRIENTE_MAXIMA * self.capacidad:
            self.ah += corriente * dt / 3600
        self.ah = min(max(self.ah, 0.0), self.capacidad)

        lleno = d["bateria_v"] >= self.v_lleno_celda * d["celdas"]
        cola = 0 < corriente <= CORRIENTE_COLA * self.capacidad
        if lleno and cola:
            self.ah = self.capacidad
            self.calibrado = True

        if dt is None or dt > 0:
            self.t = ahora
        try:
            self._guardar()
        except OSError:
            pass  # sin disco la cuenta sigue en memoria
        return {"pct": round(100 * self.ah / self.capacidad), "calibrado": self.calibrado}
