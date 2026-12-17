"""«Iniciar con Windows»: un valor en HKCU\\...\\Run, sin permisos de administrador."""
import winreg

CLAVE = r"Software\Microsoft\Windows\CurrentVersion\Run"
NOMBRE = "EstacionSolar"


def activado(nombre=NOMBRE):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLAVE) as k:
            winreg.QueryValueEx(k, nombre)
            return True
    except OSError:
        return False


def activar(orden, nombre=NOMBRE):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLAVE) as k:
        winreg.SetValueEx(k, nombre, 0, winreg.REG_SZ, orden)


def desactivar(nombre=NOMBRE):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLAVE, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, nombre)
    except OSError:
        pass
