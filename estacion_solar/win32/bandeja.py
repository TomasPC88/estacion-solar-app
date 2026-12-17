"""Icono en la bandeja de Windows con Shell_NotifyIconW, una ventana oculta para recibir
los clics, menú emergente y notificaciones. Solo ctypes."""
import ctypes
from ctypes import wintypes

from .. import registro

_u32 = ctypes.WinDLL("user32", use_last_error=True)
_s32 = ctypes.WinDLL("shell32", use_last_error=True)
_k32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

WM_DESTROY, WM_CLOSE, WM_TIMER, WM_NULL, WM_APP = 0x0002, 0x0010, 0x0113, 0x0000, 0x8000
WM_LBUTTONUP, WM_RBUTTONUP = 0x0202, 0x0205
WM_BANDEJA = WM_APP + 1
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x1, 0x2, 0x4, 0x10
NIIF_INFO, NIIF_WARNING, NIIF_NOSOUND = 0x1, 0x2, 0x10
MF_STRING, MF_GRAYED, MF_CHECKED, MF_SEPARATOR = 0x0, 0x1, 0x8, 0x800
TPM_RIGHTBUTTON, TPM_RETURNCMD = 0x2, 0x100
IDI_APPLICATION = 32512


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE),
                ("hIcon", wintypes.HICON), ("hCursor", wintypes.HANDLE),
                ("hbrBackground", wintypes.HBRUSH), ("lpszMenuName", wintypes.LPCWSTR),
                ("lpszClassName", wintypes.LPCWSTR)]


class GUID(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD),
                ("d", ctypes.c_ubyte * 8)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
                ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT),
                ("hIcon", wintypes.HICON), ("szTip", wintypes.WCHAR * 128),
                ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD),
                ("szInfo", wintypes.WCHAR * 256), ("uTimeoutOrVersion", wintypes.UINT),
                ("szInfoTitle", wintypes.WCHAR * 64), ("dwInfoFlags", wintypes.DWORD),
                ("guidItem", GUID), ("hBalloonIcon", wintypes.HICON)]


class MSG(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("message", wintypes.UINT), ("wParam", wintypes.WPARAM),
                ("lParam", wintypes.LPARAM), ("time", wintypes.DWORD), ("pt", wintypes.POINT)]


_u32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_u32.DefWindowProcW.restype = LRESULT
_u32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
_u32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                 ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                 wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
_u32.CreateWindowExW.restype = wintypes.HWND
_u32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
_u32.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, wintypes.UINT, wintypes.LPVOID]
_u32.GetMessageW.argtypes = [ctypes.POINTER(MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
_u32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
_u32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
_u32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_u32.CreatePopupMenu.restype = wintypes.HMENU
_u32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
_u32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, wintypes.HWND, wintypes.LPVOID]
_u32.DestroyMenu.argtypes = [wintypes.HMENU]
_u32.SetForegroundWindow.argtypes = [wintypes.HWND]
_u32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
_u32.DestroyWindow.argtypes = [wintypes.HWND]
_u32.LoadIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPVOID]
_u32.LoadIconW.restype = wintypes.HICON
_s32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
_k32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
_k32.GetModuleHandleW.restype = wintypes.HMODULE

ESTILOS = {"gris": MF_STRING | MF_GRAYED, "marcado": MF_STRING | MF_CHECKED, "": MF_STRING,
           "separador": MF_SEPARATOR}


class Bandeja:
    """al_refrescar() se llama cada `cada_ms`; al_clic_izquierdo(); menu() → [(id, texto, estilo)];
    al_elegir(id)."""

    def __init__(self, al_refrescar, al_clic_izquierdo, menu, al_elegir, cada_ms=2000):
        self.al_refrescar = al_refrescar
        self.al_clic_izquierdo = al_clic_izquierdo
        self.menu = menu
        self.al_elegir = al_elegir
        self.hicon = _u32.LoadIconW(None, ctypes.c_void_p(IDI_APPLICATION))
        self.tip = "Estación solar"
        self._proc = WNDPROC(self._wndproc)   # referencia viva: si se libera, Windows llama a basura
        instancia = _k32.GetModuleHandleW(None)
        nombre_clase = f"EstacionSolarBandeja{id(self)}"   # una clase por instancia: su propio wndproc
        clase = WNDCLASSW(lpfnWndProc=self._proc, hInstance=instancia, lpszClassName=nombre_clase)
        _u32.RegisterClassW(ctypes.byref(clase))
        self.hwnd = _u32.CreateWindowExW(0, nombre_clase, "Estación solar", 0,
                                         0, 0, 0, 0, None, None, instancia, None)
        self.msg_taskbar = _u32.RegisterWindowMessageW("TaskbarCreated")
        self._notificar_icono(NIM_ADD)
        _u32.SetTimer(self.hwnd, 1, cada_ms, None)

    def _datos(self, flags):
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd, nid.uID, nid.uFlags = self.hwnd, 1, flags
        nid.uCallbackMessage = WM_BANDEJA
        nid.hIcon = self.hicon
        nid.szTip = self.tip
        return nid

    def _notificar_icono(self, accion):
        return _s32.Shell_NotifyIconW(accion, ctypes.byref(self._datos(NIF_MESSAGE | NIF_ICON | NIF_TIP)))

    def poner(self, hicon, tip):
        self.hicon, self.tip = hicon, tip[:127]
        if not self._notificar_icono(NIM_MODIFY):
            # El icono no existe: al iniciar sesión la barra de tareas aún no estaba lista.
            self._notificar_icono(NIM_ADD)

    def notificar(self, titulo, texto, aviso=False):
        nid = self._datos(NIF_INFO)
        nid.szInfoTitle, nid.szInfo = titulo[:63], texto[:255]
        # El aviso de batería baja suena; el resumen al hacer clic, no.
        nid.dwInfoFlags = NIIF_WARNING if aviso else NIIF_INFO | NIIF_NOSOUND
        _s32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))

    def _mostrar_menu(self):
        hmenu = _u32.CreatePopupMenu()
        for ident, texto, estilo in self.menu():
            _u32.AppendMenuW(hmenu, ESTILOS[estilo], ident or 0, texto or None)
        punto = wintypes.POINT()
        _u32.GetCursorPos(ctypes.byref(punto))
        _u32.SetForegroundWindow(self.hwnd)   # sin esto el menú no se cierra al hacer clic fuera
        elegido = _u32.TrackPopupMenu(hmenu, TPM_RIGHTBUTTON | TPM_RETURNCMD,
                                      punto.x, punto.y, 0, self.hwnd, None)
        _u32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
        _u32.DestroyMenu(hmenu)
        if elegido:
            self.al_elegir(elegido)

    def _wndproc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_BANDEJA:
                if lparam == WM_LBUTTONUP:
                    self.al_clic_izquierdo()
                elif lparam == WM_RBUTTONUP:
                    self._mostrar_menu()
                return 0
            if msg == WM_TIMER:
                self.al_refrescar()
                return 0
            if msg == self.msg_taskbar:   # el Explorador se reinició: volver a poner el icono
                self._notificar_icono(NIM_ADD)
                return 0
            if msg == WM_CLOSE:
                _u32.DestroyWindow(hwnd)
                return 0
            if msg == WM_DESTROY:
                self._notificar_icono(NIM_DELETE)
                _u32.PostQuitMessage(0)
                return 0
        except Exception as e:   # un fallo en un clic no debe cerrar la aplicación
            registro.anotar(e)
        return _u32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def cerrar(self):
        _u32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)

    def bucle(self):
        msg = MSG()
        while _u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            _u32.TranslateMessage(ctypes.byref(msg))
            _u32.DispatchMessageW(ctypes.byref(msg))
