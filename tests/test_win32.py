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


if __name__ == "__main__":
    unittest.main()
