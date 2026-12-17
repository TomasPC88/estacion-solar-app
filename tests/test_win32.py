"""Pruebas que solo pueden correr en Windows (GitHub Actions)."""
import sys
import unittest

from estacion_solar import lector


@unittest.skipUnless(sys.platform == "win32", "solo en Windows")
class SerieWindows(unittest.TestCase):
    def test_listar_no_falla(self):
        from estacion_solar.win32 import serie
        for com, vid, pid in serie.listar_com():
            self.assertTrue(com.upper().startswith("COM"))

    def test_com_inexistente(self):
        from estacion_solar.win32 import serie
        with self.assertRaises(lector.PuertoInexistente):
            serie.PuertoCOM("COM250", 19200)

    def test_medir_sin_estacion(self):
        with self.assertRaises(lector.ErrorLectura):
            lector.medir(dict(lector.POR_DEFECTO, puerto="COM250"))


@unittest.skipUnless(sys.platform == "win32", "solo en Windows")
class BandejaWindows(unittest.TestCase):
    def test_crea_y_cierra(self):
        from estacion_solar import presentacion
        from estacion_solar.win32 import bandeja, icono
        llamadas = []
        b = bandeja.Bandeja(lambda: llamadas.append("t"), lambda: None, lambda: [], lambda i: None, cada_ms=50)
        h = icono.crear_hicon(presentacion.diseno_icono(None), 16)
        b.poner(h, "Estación solar: prueba")
        b.notificar("Prueba", "Texto")
        import threading
        threading.Timer(0.5, b.cerrar).start()
        b.bucle()                      # debe terminar al cerrar la ventana
        icono.destruir(h)
        self.assertTrue(llamadas)      # el temporizador llegó a dispararse


@unittest.skipUnless(sys.platform == "win32", "solo en Windows")
class AutoarranqueWindows(unittest.TestCase):
    def test_activar_y_desactivar(self):
        from estacion_solar.win32 import autoarranque
        nombre = "EstacionSolarPrueba"
        autoarranque.activar('"C:\\prueba.exe"', nombre)
        self.assertTrue(autoarranque.activado(nombre))
        autoarranque.desactivar(nombre)
        self.assertFalse(autoarranque.activado(nombre))


if __name__ == "__main__":
    unittest.main()
