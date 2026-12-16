"""Lectura de inversores solares híbridos con mapa de registros tipo MUST PV1800
por Modbus RTU, y estimación del % de batería a partir del voltaje.

Solo usa la función 3 (leer registros): no cambia ningún ajuste del equipo.
"""
import configparser
import os
import select
import termios
import time

RUTA_CONFIG = os.path.expanduser("~/.config/estacion-solar/config.ini")

POR_DEFECTO = {"puerto": "/dev/ttyUSB0", "esclavo": 4, "baudios": 19200,
               "quimica": "lifepo4", "r_interna": 0.02, "intervalo": 10}

BAUDIOS = {2400: termios.B2400, 4800: termios.B4800, 9600: termios.B9600,
           19200: termios.B19200, 38400: termios.B38400, 57600: termios.B57600,
           115200: termios.B115200}

# Voltaje por celda en reposo -> %
CURVAS = {
    "lifepo4": [(2.50, 0), (3.00, 10), (3.20, 20), (3.22, 30), (3.25, 40), (3.26, 50),
                (3.27, 60), (3.30, 70), (3.32, 80), (3.35, 90), (3.40, 100)],
    "plomo": [(1.75, 0), (1.93, 10), (1.96, 20), (1.98, 30), (2.00, 40), (2.02, 50),
              (2.04, 60), (2.06, 70), (2.08, 80), (2.10, 90), (2.12, 100)],
}

ESTADOS = {0: "encendiendo", 1: "autotest", 2: "con batería (sin red)", 3: "con red",
           4: "bypass", 5: "detenido", 6: "cargando desde la red"}


class ErrorLectura(Exception):
    """Error con un mensaje listo para mostrar al usuario."""


def cargar_config(ruta=RUTA_CONFIG):
    c = dict(POR_DEFECTO)
    cp = configparser.ConfigParser()
    if cp.read(ruta) and cp.has_section("estacion"):
        s = cp["estacion"]
        try:
            c["puerto"] = s.get("puerto", c["puerto"])
            c["esclavo"] = s.getint("esclavo", c["esclavo"])
            c["baudios"] = s.getint("baudios", c["baudios"])
            c["quimica"] = s.get("quimica", c["quimica"]).strip().lower()
            c["r_interna"] = s.getfloat("r_interna", c["r_interna"])
            c["intervalo"] = s.getint("intervalo", c["intervalo"])
        except ValueError as e:
            raise ErrorLectura(f"Valor no válido en {ruta}: {e}")
    if c["baudios"] not in BAUDIOS:
        raise ErrorLectura(f"Velocidad no soportada: {c['baudios']}. Usa una de {sorted(BAUDIOS)}")
    if c["quimica"] not in CURVAS:
        raise ErrorLectura(f"Química desconocida: {c['quimica']}. Usa una de {sorted(CURVAS)}")
    return c


def crc16(data):
    c = 0xFFFF
    for b in data:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ 0xA001 if c & 1 else c >> 1
    return bytes([c & 0xFF, c >> 8])


def porcentaje(v_celda, quimica="lifepo4"):
    if quimica not in CURVAS:
        raise ValueError(f"química desconocida: {quimica}")
    curva = CURVAS[quimica]
    if v_celda <= curva[0][0]:
        return 0.0
    for (v0, p0), (v1, p1) in zip(curva, curva[1:]):
        if v_celda <= v1:
            return p0 + (p1 - p0) * (v_celda - v0) / (v1 - v0)
    return 100.0


def porcentaje_lifepo4(v_celda):
    return porcentaje(v_celda, "lifepo4")


def celdas_por_tension(nominal, quimica="lifepo4"):
    """Celdas en serie a partir de la tensión nominal del sistema (registro 25275)."""
    por_12v = 4 if quimica == "lifepo4" else 6      # celdas por cada 12 V nominales
    if nominal not in (12, 24, 48):
        nominal = 24
    return por_12v * nominal // 12


def con_signo(v):
    return v - 65536 if v >= 32768 else v


def decodificar(inv, bat, car, quimica="lifepo4", r_interna=0.02):
    """inv: 40 registros desde 25201; bat: 4 desde 25273; car: 10 desde 15201."""
    v_bat = inv[4] / 10
    descargando = con_signo(bat[3]) < 0      # 25276 negativo = descargando
    i_bat = -bat[1] if descargando else bat[1]
    celdas = celdas_por_tension(bat[2], quimica)
    v_reposo = v_bat - i_bat * r_interna
    return {
        "bateria_pct": round(porcentaje(v_reposo / celdas, quimica)),
        "bateria_v": v_bat,
        "bateria_a": i_bat,
        "bateria_w": -bat[0] if descargando else bat[0],
        "estado": ESTADOS.get(inv[0], f"desconocido ({inv[0]})"),
        "paneles_v": car[4] / 10,
        "salida_v": inv[5] / 10,
        "salida_hz": inv[24] / 100,
        "consumo_w": inv[14],
        "consumo_pct": inv[15],
        "temperatura_c": inv[32],
        "estimacion_fiable": i_bat <= 0,     # cargando infla el voltaje
    }


def validar_respuesta(buf, n):
    """Devuelve los n registros si la respuesta de función 3 es completa y su CRC es bueno."""
    largo = 5 + 2 * n
    if len(buf) < largo or buf[1] != 3 or buf[2] != 2 * n:
        return None
    if crc16(buf[:largo - 2]) != buf[largo - 2:largo]:
        return None
    return [int.from_bytes(buf[3 + 2 * i:5 + 2 * i], "big") for i in range(n)]


def _abrir(config):
    try:
        fd = os.open(config["puerto"], os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    except FileNotFoundError:
        raise ErrorLectura(f"Estación no conectada ({config['puerto']} no existe)")
    except PermissionError:
        raise ErrorLectura(f"Sin permiso para {config['puerto']}: añade tu usuario al grupo "
                           "dialout (sudo usermod -aG dialout $USER) y vuelve a iniciar sesión")
    a = termios.tcgetattr(fd)
    a[0] = a[1] = a[3] = 0
    a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
    a[4] = a[5] = BAUDIOS[config["baudios"]]
    termios.tcsetattr(fd, termios.TCSANOW, a)
    return fd


def _leer(fd, esclavo, reg, n):
    for _ in range(3):
        termios.tcflush(fd, termios.TCIFLUSH)
        f = bytes([esclavo, 3, reg >> 8, reg & 255, 0, n])
        os.write(fd, f + crc16(f))
        buf, fin = b"", time.time() + 0.6
        while time.time() < fin:
            if select.select([fd], [], [], 0.05)[0]:
                buf += os.read(fd, 512)
            if len(buf) >= 5 + 2 * n or (len(buf) >= 2 and buf[1] & 0x80):
                break
        regs = validar_respuesta(buf, n)
        if regs is not None:
            return regs
        time.sleep(0.15)
    raise ErrorLectura("La estación no responde (revisa el cable y la configuración)")


def medir(config=None):
    config = config or cargar_config()
    fd = _abrir(config)
    try:
        inv = _leer(fd, config["esclavo"], 25201, 40)
        bat = _leer(fd, config["esclavo"], 25273, 4)
        car = _leer(fd, config["esclavo"], 15201, 10)
    except OSError as e:
        raise ErrorLectura(f"Error de comunicación: {e}")
    finally:
        os.close(fd)
    return decodificar(inv, bat, car, config["quimica"], config["r_interna"])
