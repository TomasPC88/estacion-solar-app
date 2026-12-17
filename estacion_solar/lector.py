"""Lectura de inversores solares híbridos con mapa de registros tipo MUST PV1800
por Modbus RTU, y estimación del % de batería a partir del voltaje.

Solo usa la función 3 (leer registros): no cambia ningún ajuste del equipo.
"""
import configparser
import os
import sys
import time

WINDOWS = sys.platform == "win32"
if not WINDOWS:
    import fcntl
    import select
    import termios

if WINDOWS:
    RUTA_CONFIG = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")),
                               "estacion-solar", "config.ini")
else:
    RUTA_CONFIG = os.path.expanduser("~/.config/estacion-solar/config.ini")

POR_DEFECTO = {"puerto": "auto" if WINDOWS else "/dev/ttyUSB0", "esclavo": 4, "baudios": 19200,
               "quimica": "lifepo4", "r_interna": 0.02, "intervalo": 10,
               "capacidad_ah": 0.0}

BAUDIOS = (2400, 4800, 9600, 19200, 38400, 57600, 115200)

# Adaptadores USB-serie habituales (VID, PID); los mismos que la regla udev del paquete .deb
ADAPTADORES = ((0x1A86, 0x7523), (0x1A86, 0x7522), (0x1A86, 0x5523),
               (0x10C4, 0xEA60), (0x067B, 0x2303), (0x0403, 0x6001))
INTENTOS_APERTURA = 12   # × 0,25 s: si otro programa tiene el COM, esperar unos 3 s

# Voltaje por celda en reposo -> %
CURVAS = {
    "lifepo4": [(2.50, 0), (3.00, 10), (3.20, 20), (3.22, 30), (3.25, 40), (3.26, 50),
                (3.27, 60), (3.30, 70), (3.32, 80), (3.35, 90), (3.40, 100)],
    "plomo": [(1.75, 0), (1.93, 10), (1.96, 20), (1.98, 30), (2.00, 40), (2.02, 50),
              (2.04, 60), (2.06, 70), (2.08, 80), (2.10, 90), (2.12, 100)],
}

ESTADOS = {0: "encendiendo", 1: "autotest", 2: "con batería (sin red)", 3: "con red",
           4: "con red (bypass)", 5: "detenido", 6: "cargando desde la red"}


class ErrorLectura(Exception):
    """Error con un mensaje listo para mostrar al usuario."""


def _leer_campos(ruta):
    """Devuelve (config, avisos): los campos válidos del archivo y un aviso por cada inválido."""
    c = dict(POR_DEFECTO)
    avisos = []
    cp = configparser.ConfigParser()
    try:
        leidos = cp.read(ruta, encoding="utf-8-sig")
    except configparser.Error as e:
        return c, [f"No se pudo leer {ruta}: {e}"]
    if not leidos or not cp.has_section("estacion"):
        return c, avisos
    s = cp["estacion"]
    validos = {
        "puerto": (str, lambda v: bool(v.strip())),
        "esclavo": (int, lambda v: 1 <= v <= 247),
        "baudios": (int, lambda v: v in BAUDIOS),
        "quimica": (lambda v: v.strip().lower(), lambda v: v in CURVAS),
        "r_interna": (float, lambda v: 0 <= v < 1),
        "intervalo": (int, lambda v: v >= 1),
        "capacidad_ah": (float, lambda v: v >= 0),
    }
    for clave, (convertir, valido) in validos.items():
        if clave not in s:
            continue
        try:
            valor = convertir(s[clave])
        except ValueError:
            valor = None
        if valor is None or not valido(valor):
            avisos.append(f"Valor no válido en {ruta}: {clave} = {s[clave]} (uso {c[clave]})")
        else:
            c[clave] = valor
    return c, avisos


def cargar_config_tolerante(ruta=RUTA_CONFIG):
    """Para la app: conserva los campos válidos y devuelve los avisos para mostrarlos."""
    return _leer_campos(ruta)


def cargar_config(ruta=RUTA_CONFIG):
    """Para la terminal: cualquier valor inválido es un error."""
    c, avisos = _leer_campos(ruta)
    if avisos:
        raise ErrorLectura("; ".join(avisos))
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
    # 25273 (W) y 25274 (A) llevan signo: positivo = descarga, negativo = carga.
    # Aquí se invierte para que + sea carga y − descarga.
    w_bat = -con_signo(bat[0])
    i_bat = -con_signo(bat[1])
    celdas = celdas_por_tension(bat[2], quimica)
    v_reposo = v_bat - i_bat * r_interna
    # 25274 son amperios enteros; potencia / voltaje da más resolución para contar Ah
    a_fina = w_bat / v_bat if v_bat > 0 else float(i_bat)
    return {
        "bateria_pct": round(porcentaje(v_reposo / celdas, quimica)),
        "bateria_a_fina": a_fina,
        "celdas": celdas,
        "bateria_v": v_bat,
        "bateria_a": i_bat,
        "bateria_w": w_bat,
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
    except OSError as e:
        raise ErrorLectura(f"No se puede abrir {config['puerto']}: {e.strerror}")
    try:
        a = termios.tcgetattr(fd)
        a[0] = a[1] = a[3] = 0
        a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        a[4] = a[5] = getattr(termios, f"B{config['baudios']}")
        termios.tcsetattr(fd, termios.TCSANOW, a)
    except (OSError, termios.error) as e:
        os.close(fd)
        raise ErrorLectura(f"{config['puerto']} no es un puerto serie utilizable: {e}")
    return fd


def _leer(fd, esclavo, reg, n):
    for _ in range(3):
        termios.tcflush(fd, termios.TCIFLUSH)
        f = bytes([esclavo, 3, reg >> 8, reg & 255, 0, n])
        os.write(fd, f + crc16(f))
        buf, fin = b"", time.monotonic() + 0.6
        while time.monotonic() < fin:
            if select.select([fd], [], [], 0.05)[0]:
                try:
                    buf += os.read(fd, 512)
                except BlockingIOError:
                    continue
            if len(buf) >= 5 + 2 * n or (len(buf) >= 2 and buf[1] & 0x80):
                break
        regs = validar_respuesta(buf, n)
        if regs is not None:
            return regs
        time.sleep(0.15)
    raise ErrorLectura("La estación no responde (revisa el cable y la configuración)")


def vid_pid_de(nombre):
    """(vid, pid) de un nombre de dispositivo de Windows: «VID_1A86&PID_7523» (USB) o
    «VID_0403+PID_6001+serie» (FTDIBUS). None si no lo es."""
    import re
    m = re.match(r"VID_([0-9A-F]{4})[&+]PID_([0-9A-F]{4})", nombre, re.I)
    return (int(m.group(1), 16), int(m.group(2), 16)) if m else None


def elegir_puerto(puertos):
    """puertos: [(dispositivo, vid, pid)]. El primero que sea un adaptador conocido, o None."""
    for dispositivo, vid, pid in puertos:
        if (vid, pid) in ADAPTADORES:
            return dispositivo
    return None


def _leer_serie(ser, esclavo, reg, n):
    for _ in range(3):
        ser.reset_input_buffer()
        f = bytes([esclavo, 3, reg >> 8, reg & 255, 0, n])
        ser.write(f + crc16(f))
        regs = validar_respuesta(ser.read(5 + 2 * n), n)
        if regs is not None:
            return regs
        time.sleep(0.15)
    raise ErrorLectura("La estación no responde (revisa el cable y la configuración)")


class PuertoOcupado(Exception):
    """El COM existe pero lo tiene abierto otro programa."""


class PuertoInexistente(Exception):
    """El COM no existe (adaptador desenchufado)."""


def medir_serie(config, abrir=None, listar=None, espera=0.25):
    """Lectura por el puerto COM de Windows. abrir(puerto, baudios) devuelve un objeto con
    reset_input_buffer/write/read/close; abrir y listar se inyectan en las pruebas."""
    if abrir is None or listar is None:
        from .win32 import serie
        abrir, listar = abrir or serie.PuertoCOM, listar or serie.listar_com
    puerto = config["puerto"]
    if puerto.startswith("\\\\.\\"):
        puerto = puerto[4:]
    if puerto == "auto" or puerto.startswith("/dev/"):   # una ruta de Linux no sirve en Windows
        puerto = elegir_puerto(listar())
        if puerto is None:
            raise ErrorLectura("Estación no conectada (no se encuentra ningún adaptador USB-serie)")
    ser = None
    for _ in range(INTENTOS_APERTURA):
        try:
            ser = abrir(puerto, config["baudios"])
            break
        except PuertoInexistente:
            raise ErrorLectura(f"Estación no conectada ({puerto} no existe)")
        except PuertoOcupado:
            time.sleep(espera)   # el COM lo tiene otro programa: esperar su turno
        except OSError as e:
            raise ErrorLectura(f"No se puede abrir {puerto}: {e.strerror or e}")
    if ser is None:
        raise ErrorLectura(f"{puerto} está ocupado por otro programa")
    try:
        inv = _leer_serie(ser, config["esclavo"], 25201, 40)
        bat = _leer_serie(ser, config["esclavo"], 25273, 4)
        car = _leer_serie(ser, config["esclavo"], 15201, 10)
    except OSError as e:
        raise ErrorLectura(f"Error de comunicación (¿se desconectó la estación?): {e}")
    finally:
        ser.close()
    return decodificar(inv, bat, car, config["quimica"], config["r_interna"])


def medir(config=None):
    config = config or cargar_config()
    if WINDOWS:
        return medir_serie(config)
    fd = _abrir(config)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)   # otro programa leyendo a la vez espera su turno
        inv = _leer(fd, config["esclavo"], 25201, 40)
        bat = _leer(fd, config["esclavo"], 25273, 4)
        car = _leer(fd, config["esclavo"], 15201, 10)
    except (OSError, termios.error) as e:
        raise ErrorLectura(f"Error de comunicación (¿se desconectó la estación?): {e}")
    finally:
        os.close(fd)
    return decodificar(inv, bat, car, config["quimica"], config["r_interna"])
