"""Puerto COM de Windows con la API Win32 directamente (sin pyserial)."""
import ctypes
import re
import winreg
from ctypes import wintypes

from ..lector import PuertoInexistente, PuertoOcupado, vid_pid_de

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3
PURGE_TXCLEAR = 0x0004
PURGE_RXCLEAR = 0x0008
INVALID_HANDLE_VALUE = wintypes.HANDLE(-1).value
ERRORES_INEXISTENTE = (2, 3)      # ERROR_FILE_NOT_FOUND, ERROR_PATH_NOT_FOUND
ERROR_ACCESS_DENIED = 5


class DCB(ctypes.Structure):
    _fields_ = [("DCBlength", wintypes.DWORD), ("BaudRate", wintypes.DWORD),
                ("fBits", wintypes.DWORD), ("wReserved", wintypes.WORD),
                ("XonLim", wintypes.WORD), ("XoffLim", wintypes.WORD),
                ("ByteSize", ctypes.c_ubyte), ("Parity", ctypes.c_ubyte),
                ("StopBits", ctypes.c_ubyte), ("XonChar", ctypes.c_char),
                ("XoffChar", ctypes.c_char), ("ErrorChar", ctypes.c_char),
                ("EofChar", ctypes.c_char), ("EvtChar", ctypes.c_char),
                ("wReserved1", wintypes.WORD)]


class COMMTIMEOUTS(ctypes.Structure):
    _fields_ = [("ReadIntervalTimeout", wintypes.DWORD),
                ("ReadTotalTimeoutMultiplier", wintypes.DWORD),
                ("ReadTotalTimeoutConstant", wintypes.DWORD),
                ("WriteTotalTimeoutMultiplier", wintypes.DWORD),
                ("WriteTotalTimeoutConstant", wintypes.DWORD)]


_k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                             wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
_k32.CreateFileW.restype = wintypes.HANDLE
_k32.CloseHandle.argtypes = [wintypes.HANDLE]
_k32.SetupComm.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD]
_k32.GetCommState.argtypes = [wintypes.HANDLE, ctypes.POINTER(DCB)]
_k32.SetCommState.argtypes = [wintypes.HANDLE, ctypes.POINTER(DCB)]
_k32.SetCommTimeouts.argtypes = [wintypes.HANDLE, ctypes.POINTER(COMMTIMEOUTS)]
_k32.PurgeComm.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_k32.ReadFile.argtypes = [wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD,
                          ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]
_k32.WriteFile.argtypes = [wintypes.HANDLE, wintypes.LPCVOID, wintypes.DWORD,
                           ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]


def _comprobar(ok):
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())


class PuertoCOM:
    """8N1, sin control de flujo, DTR y RTS activos; lecturas con tiempo límite de 0,6 s."""

    def __init__(self, puerto, baudios):
        h = _k32.CreateFileW("\\\\.\\" + puerto, GENERIC_READ | GENERIC_WRITE, 0, None,
                             OPEN_EXISTING, 0, None)
        if h == INVALID_HANDLE_VALUE or h is None:
            error = ctypes.get_last_error()
            if error in ERRORES_INEXISTENTE:
                raise PuertoInexistente(puerto)
            if error == ERROR_ACCESS_DENIED:
                raise PuertoOcupado(puerto)
            raise ctypes.WinError(error)
        self.h = h
        try:
            _comprobar(_k32.SetupComm(h, 4096, 4096))
            dcb = DCB()
            dcb.DCBlength = ctypes.sizeof(DCB)
            _comprobar(_k32.GetCommState(h, ctypes.byref(dcb)))
            dcb.BaudRate = baudios
            dcb.fBits = 0x0001 | 0x0010 | 0x1000   # fBinary, DTR activo, RTS activo
            dcb.ByteSize, dcb.Parity, dcb.StopBits = 8, 0, 0
            _comprobar(_k32.SetCommState(h, ctypes.byref(dcb)))
            tiempos = COMMTIMEOUTS(50, 0, 600, 0, 500)
            _comprobar(_k32.SetCommTimeouts(h, ctypes.byref(tiempos)))
        except OSError:
            self.close()
            raise

    def reset_input_buffer(self):
        _comprobar(_k32.PurgeComm(self.h, PURGE_RXCLEAR | PURGE_TXCLEAR))

    def write(self, datos):
        escritos = wintypes.DWORD()
        _comprobar(_k32.WriteFile(self.h, datos, len(datos), ctypes.byref(escritos), None))
        if escritos.value != len(datos):
            raise OSError(f"solo se escribieron {escritos.value} de {len(datos)} bytes")

    def read(self, n):
        datos = b""
        while len(datos) < n:
            buf = ctypes.create_string_buffer(n - len(datos))
            leidos = wintypes.DWORD()
            _comprobar(_k32.ReadFile(self.h, buf, n - len(datos), ctypes.byref(leidos), None))
            if leidos.value == 0:
                break   # tiempo límite: devolver lo que haya
            datos += buf.raw[:leidos.value]
        return datos

    def close(self):
        if getattr(self, "h", None):
            _k32.CloseHandle(self.h)
            self.h = None


def _subclaves(clave):
    i = 0
    while True:
        try:
            yield winreg.EnumKey(clave, i)
        except OSError:
            return
        i += 1


def listar_com():
    """[(COMn, vid, pid)] de los puertos presentes; vid/pid None si no es un USB conocido."""
    presentes = set()
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM") as k:
            i = 0
            while True:
                try:
                    presentes.add(winreg.EnumValue(k, i)[1])
                except OSError:
                    break
                i += 1
    except OSError:
        return []
    usb = {}
    # Los USB normales están en Enum\USB; los FTDI con su driver VCP, en Enum\FTDIBUS.
    for rama in (r"SYSTEM\CurrentControlSet\Enum\USB", r"SYSTEM\CurrentControlSet\Enum\FTDIBUS"):
        try:
            raiz = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rama)
        except OSError:
            continue
        with raiz:
            for dispositivo in _subclaves(raiz):
                ids = vid_pid_de(dispositivo)
                if not ids:
                    continue
                try:
                    kd = winreg.OpenKey(raiz, dispositivo)
                except OSError:
                    continue   # una clave sin permiso no debe cortar la búsqueda
                with kd:
                    for instancia in _subclaves(kd):
                        try:
                            with winreg.OpenKey(kd, instancia + r"\Device Parameters") as kp:
                                com = winreg.QueryValueEx(kp, "PortName")[0]
                        except OSError:
                            continue
                        usb[com] = ids

    def numero(com):
        m = re.search(r"\d+", com)
        return int(m.group()) if m else 0
    return [(com, *usb.get(com, (None, None))) for com in sorted(presentes, key=numero)]
