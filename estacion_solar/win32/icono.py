"""Icono de la bandeja dibujado con GDI: cuadrado redondeado de color con el número en blanco."""
import ctypes
from ctypes import wintypes

_gdi = ctypes.WinDLL("gdi32", use_last_error=True)
_u32 = ctypes.WinDLL("user32", use_last_error=True)

BI_RGB = 0
DIB_RGB_COLORS = 0
FW_BOLD = 700
DEFAULT_CHARSET = 1
ANTIALIASED_QUALITY = 4
TRANSPARENT = 1
DT_CENTER, DT_VCENTER, DT_SINGLELINE = 0x1, 0x4, 0x20
NULL_PEN = 8


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


class ICONINFO(ctypes.Structure):
    _fields_ = [("fIcon", wintypes.BOOL), ("xHotspot", wintypes.DWORD), ("yHotspot", wintypes.DWORD),
                ("hbmMask", wintypes.HBITMAP), ("hbmColor", wintypes.HBITMAP)]


_gdi.CreateCompatibleDC.argtypes = [wintypes.HDC]
_gdi.CreateCompatibleDC.restype = wintypes.HDC
_gdi.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.POINTER(BITMAPINFOHEADER), wintypes.UINT,
                                  ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
_gdi.CreateDIBSection.restype = wintypes.HBITMAP
_gdi.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
_gdi.SelectObject.restype = wintypes.HGDIOBJ
_gdi.DeleteObject.argtypes = [wintypes.HGDIOBJ]
_gdi.DeleteDC.argtypes = [wintypes.HDC]
_gdi.CreateSolidBrush.argtypes = [wintypes.COLORREF]
_gdi.CreateSolidBrush.restype = wintypes.HBRUSH
_gdi.GetStockObject.argtypes = [ctypes.c_int]
_gdi.GetStockObject.restype = wintypes.HGDIOBJ
_gdi.RoundRect.argtypes = [wintypes.HDC] + [ctypes.c_int] * 6
_gdi.CreateFontW.argtypes = [ctypes.c_int] * 5 + [wintypes.DWORD] * 8 + [wintypes.LPCWSTR]
_gdi.CreateFontW.restype = wintypes.HFONT
_gdi.SetBkMode.argtypes = [wintypes.HDC, ctypes.c_int]
_gdi.SetTextColor.argtypes = [wintypes.HDC, wintypes.COLORREF]
_gdi.CreateBitmap.argtypes = [ctypes.c_int, ctypes.c_int, wintypes.UINT, wintypes.UINT, ctypes.c_void_p]
_gdi.CreateBitmap.restype = wintypes.HBITMAP
_gdi.GdiFlush.argtypes = []
_u32.DrawTextW.argtypes = [wintypes.HDC, wintypes.LPCWSTR, ctypes.c_int,
                           ctypes.POINTER(wintypes.RECT), wintypes.UINT]
_u32.CreateIconIndirect.argtypes = [ctypes.POINTER(ICONINFO)]
_u32.CreateIconIndirect.restype = wintypes.HICON
_u32.DestroyIcon.argtypes = [wintypes.HICON]


def _colorref(hexa):
    r, g, b = int(hexa[1:3], 16), int(hexa[3:5], 16), int(hexa[5:7], 16)
    return r | (g << 8) | (b << 16)


def _dibujar(diseno, tam):
    """Devuelve (dc, mapa de bits, puntero a los píxeles BGRA) con el icono dibujado."""
    if tam <= 0:
        raise OSError("tamaño de icono no válido")
    dc = _gdi.CreateCompatibleDC(None)
    if not dc:
        raise ctypes.WinError(ctypes.get_last_error())
    cab = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), tam, -tam, 1, 32, BI_RGB, 0, 0, 0, 0, 0)
    bits = ctypes.c_void_p()
    bmp = _gdi.CreateDIBSection(dc, ctypes.byref(cab), DIB_RGB_COLORS, ctypes.byref(bits), None, 0)
    if not bmp or not bits.value:
        if bmp:
            _gdi.DeleteObject(bmp)
        _gdi.DeleteDC(dc)
        raise OSError("no se pudo crear el mapa de bits del icono (¿recursos GDI agotados?)")
    anterior = _gdi.SelectObject(dc, bmp)
    ctypes.memset(bits, 0, tam * tam * 4)

    pincel = _gdi.CreateSolidBrush(_colorref(diseno["fondo"]))
    fuente = _gdi.CreateFontW(-round(tam * diseno["letra"]), 0, 0, 0, FW_BOLD, 0, 0, 0,
                              DEFAULT_CHARSET, 0, 0, ANTIALIASED_QUALITY, 0, "Segoe UI")
    pincel_previo = _gdi.SelectObject(dc, pincel)
    lapiz_previo = _gdi.SelectObject(dc, _gdi.GetStockObject(NULL_PEN))
    radio = max(4, tam // 4)
    _gdi.RoundRect(dc, 0, 0, tam + 1, tam + 1, radio, radio)

    fuente_previa = _gdi.SelectObject(dc, fuente)
    _gdi.SetBkMode(dc, TRANSPARENT)
    _gdi.SetTextColor(dc, 0x00FFFFFF)
    rect = wintypes.RECT(0, 0, tam, tam)
    _u32.DrawTextW(dc, diseno["texto"], -1, ctypes.byref(rect), DT_CENTER | DT_VCENTER | DT_SINGLELINE)
    _gdi.GdiFlush()

    # GDI no escribe el canal alfa: opaco donde se pintó algo, transparente en las esquinas.
    px = (ctypes.c_ubyte * (tam * tam * 4)).from_address(bits.value)
    for i in range(0, tam * tam * 4, 4):
        if px[i] or px[i + 1] or px[i + 2]:
            px[i + 3] = 255

    # Devolver al DC lo que tenía antes: un objeto seleccionado no se puede borrar.
    _gdi.SelectObject(dc, fuente_previa)
    _gdi.SelectObject(dc, lapiz_previo)
    _gdi.SelectObject(dc, pincel_previo)
    _gdi.SelectObject(dc, anterior)
    _gdi.DeleteObject(pincel)
    _gdi.DeleteObject(fuente)
    return dc, bmp, px


def dibujar_pixeles(diseno, tam):
    """Píxeles BGRA (fila a fila, de arriba abajo); para las pruebas."""
    dc, bmp, px = _dibujar(diseno, tam)
    datos = bytes(px)
    _gdi.DeleteObject(bmp)
    _gdi.DeleteDC(dc)
    return datos


def crear_hicon(diseno, tam):
    dc, bmp, _ = _dibujar(diseno, tam)
    ceros = ctypes.create_string_buffer(((tam + 15) // 16) * 2 * tam)   # máscara definida: todo 0
    mascara = _gdi.CreateBitmap(tam, tam, 1, 1, ctypes.cast(ceros, ctypes.c_void_p))
    info = ICONINFO(True, 0, 0, mascara, bmp)
    h = _u32.CreateIconIndirect(ctypes.byref(info))
    _gdi.DeleteObject(mascara)
    _gdi.DeleteObject(bmp)
    _gdi.DeleteDC(dc)
    if not h:
        raise ctypes.WinError(ctypes.get_last_error())
    return h


def destruir(h):
    if h:
        _u32.DestroyIcon(h)
