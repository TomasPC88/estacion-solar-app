"""Fallos encontrados en la revisión del código de Windows (2026-12-17)."""
import os
import tempfile
import unittest

from estacion_solar import lector, presentacion, registro
from tests.test_puerto_serie import EquipoSimulado


class VidPid(unittest.TestCase):
    def test_usb_y_ftdi(self):
        self.assertEqual(lector.vid_pid_de("VID_1A86&PID_7523"), (0x1A86, 0x7523))
        self.assertEqual(lector.vid_pid_de("VID_10C4&PID_EA60&MI_00"), (0x10C4, 0xEA60))
        self.assertEqual(lector.vid_pid_de("VID_0403+PID_6001+A50285BIA"), (0x0403, 0x6001))
        self.assertIsNone(lector.vid_pid_de("ROOT_HUB30"))


class PuertoEnConfiguracion(unittest.TestCase):
    def medir(self, puerto, listar=lambda: [("COM7", 0x1A86, 0x7523)]):
        eq = EquipoSimulado()
        abiertos = []

        def abrir(p, b):
            abiertos.append(p)
            return eq.abrir(p, b)
        lector.medir_serie(dict(lector.POR_DEFECTO, puerto=puerto), abrir, listar=listar, espera=0)
        return abiertos[0]

    def test_ruta_de_linux_se_trata_como_auto(self):
        self.assertEqual(self.medir("/dev/ttyUSB0"), "COM7")

    def test_prefijo_de_dispositivo(self):
        self.assertEqual(self.medir("\\\\.\\COM3"), "COM3")

    def test_otro_error_al_abrir(self):
        def abrir(p, b):
            raise OSError(31, "Un dispositivo conectado al sistema no funciona")
        with self.assertRaises(lector.ErrorLectura) as cm:
            lector.medir_serie(dict(lector.POR_DEFECTO, puerto="COM3"), abrir, listar=lambda: [], espera=0)
        self.assertIn("COM3", str(cm.exception))


class ConfigConBOM(unittest.TestCase):
    def test_utf8_con_bom(self):
        f = tempfile.NamedTemporaryFile("wb", suffix=".ini", delete=False)
        f.write("﻿[estacion]\ncapacidad_ah = 100\n".encode("utf-8"))
        f.close()
        self.addCleanup(os.unlink, f.name)
        c, avisos = lector.cargar_config_tolerante(f.name)
        self.assertEqual((c["capacidad_ah"], avisos), (100.0, []))


class VistaVigente(unittest.TestCase):
    def test_vieja_se_descarta(self):
        v = {"t": 1000.0, "etiqueta": "60 %"}
        self.assertIs(presentacion.vista_vigente(v, ahora=1025.0, intervalo=10), v)
        self.assertIsNone(presentacion.vista_vigente(v, ahora=1031.0, intervalo=10))
        self.assertIsNone(presentacion.vista_vigente(None, ahora=0, intervalo=10))


class Registro(unittest.TestCase):
    def test_anota_y_limita(self):
        ruta = os.path.join(tempfile.mkdtemp(), "errores.log")
        try:
            1 / 0
        except ZeroDivisionError as e:
            registro.anotar(e, ruta, maximo=400)
        with open(ruta, encoding="utf-8") as f:
            self.assertIn("ZeroDivisionError", f.read())
        for _ in range(20):
            registro.anotar(ValueError("x" * 50), ruta, maximo=400)
        self.assertLessEqual(os.path.getsize(ruta), 800)

    def test_nunca_falla(self):
        registro.anotar(ValueError("x"), "/ruta/imposible/\0/errores.log")


if __name__ == "__main__":
    unittest.main()
