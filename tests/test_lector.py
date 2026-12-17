import sys
import unittest

from estacion_solar import lector

SOLO_LINUX = unittest.skipIf(sys.platform == "win32", "acceso al puerto de Linux (termios)")


CARGANDO = [64427, 65497, 24, 44]   # 25273..25276 leídos el 2026-12-17 cargando de la red


def registros_carga():
    inv, _, car = registros()
    inv[0], inv[4] = 4, 273              # bypass, 27,3 V
    return inv, list(CARGANDO), car


def registros(r25276=65530):
    """Registros reales leídos de la estación el 2026-12-16."""
    inv = [0] * 40
    valores = {25201: 2, 25205: 265, 25206: 1199, 25215: 155, 25216: 9,
               25225: 6000, 25233: 42}
    for reg, v in valores.items():
        inv[reg - 25201] = v
    bat = [189, 6, 24, r25276]          # 25273..25276
    car = [1, 0, 0, 0, 0, 263, 0, 0, 31, 0]   # 15201..15210, 15205 = 0 V
    return inv, bat, car


class Crc(unittest.TestCase):
    def test_respuesta_real(self):
        self.assertEqual(lector.crc16(bytes.fromhex("04030400000000")), bytes.fromhex("af33"))


class Porcentaje(unittest.TestCase):
    def test_puntos(self):
        self.assertEqual(lector.porcentaje_lifepo4(3.40), 100)
        self.assertEqual(lector.porcentaje_lifepo4(2.40), 0)
        self.assertAlmostEqual(lector.porcentaje_lifepo4(3.26), 50)
        self.assertAlmostEqual(lector.porcentaje_lifepo4(3.31), 75)
        self.assertEqual(lector.porcentaje_lifepo4(3.60), 100)


class Decodificar(unittest.TestCase):
    def test_descargando(self):
        d = lector.decodificar(*registros())
        self.assertEqual(d["bateria_v"], 26.5)
        self.assertEqual(d["bateria_a"], -6)
        self.assertEqual(d["bateria_w"], -189)
        self.assertEqual(d["estado"], "con batería (sin red)")
        self.assertIs(d["estimacion_fiable"], True)
        self.assertEqual(d["salida_v"], 119.9)
        self.assertEqual(d["salida_hz"], 60.0)
        self.assertEqual(d["consumo_w"], 155)
        self.assertEqual(d["consumo_pct"], 9)
        self.assertEqual(d["temperatura_c"], 42)
        self.assertEqual(d["paneles_v"], 0.0)
        self.assertIsInstance(d["bateria_pct"], int)

    def test_corriente_fina_y_celdas(self):
        d = lector.decodificar(*registros())
        self.assertAlmostEqual(d["bateria_a_fina"], -189 / 26.5, places=3)
        self.assertEqual(d["celdas"], 8)

    def test_corriente_fina_sin_voltaje(self):
        inv, bat, car = registros()
        inv[4] = 0
        self.assertEqual(lector.decodificar(inv, bat, car)["bateria_a_fina"], -6)

    def test_cargando(self):
        d = lector.decodificar(*registros_carga())
        self.assertEqual(d["bateria_a"], 39)
        self.assertEqual(d["bateria_w"], 1109)
        self.assertAlmostEqual(d["bateria_a_fina"], 1109 / 27.3, places=3)
        self.assertIs(d["estimacion_fiable"], False)
        self.assertGreater(d["bateria_pct"], 0)

    def test_en_reposo(self):
        inv, bat, car = registros()
        bat[0] = bat[1] = 0
        bat[3] = 0
        d = lector.decodificar(inv, bat, car)
        self.assertEqual((d["bateria_a"], d["bateria_w"], d["bateria_a_fina"]), (0, 0, 0.0))


class Celdas(unittest.TestCase):
    def test_por_tension(self):
        self.assertEqual(lector.celdas_por_tension(12), 4)
        self.assertEqual(lector.celdas_por_tension(24), 8)
        self.assertEqual(lector.celdas_por_tension(48), 16)
        self.assertEqual(lector.celdas_por_tension(0), 8)


class Plomo(unittest.TestCase):
    def test_curva(self):
        self.assertEqual(lector.porcentaje(2.13, "plomo"), 100)
        self.assertEqual(lector.porcentaje(1.70, "plomo"), 0)
        self.assertAlmostEqual(lector.porcentaje(2.02, "plomo"), 50)

    def test_quimica_desconocida(self):
        with self.assertRaises(ValueError):
            lector.porcentaje(3.3, "niquel")


class Config(unittest.TestCase):
    @SOLO_LINUX
    def test_valores_por_defecto(self):
        c = lector.cargar_config("/ruta/que/no/existe.ini")
        self.assertEqual(c, {"puerto": "/dev/ttyUSB0", "esclavo": 4, "baudios": 19200,
                             "quimica": "lifepo4", "r_interna": 0.02, "intervalo": 10,
                             "capacidad_ah": 0.0})

    def test_archivo(self):
        import tempfile, os
        with tempfile.NamedTemporaryFile("w", suffix=".ini", delete=False) as f:
            f.write("[estacion]\npuerto = /dev/ttyUSB1\nesclavo = 1\nbaudios = 9600\nquimica = plomo\n")
        try:
            c = lector.cargar_config(f.name)
        finally:
            os.unlink(f.name)
        self.assertEqual((c["puerto"], c["esclavo"], c["baudios"], c["quimica"]),
                         ("/dev/ttyUSB1", 1, 9600, "plomo"))
        self.assertEqual(c["intervalo"], 10)

    def test_baudios_no_soportados(self):
        import tempfile, os
        with tempfile.NamedTemporaryFile("w", suffix=".ini", delete=False) as f:
            f.write("[estacion]\nbaudios = 12345\n")
        try:
            with self.assertRaises(lector.ErrorLectura):
                lector.cargar_config(f.name)
        finally:
            os.unlink(f.name)


class Medir(unittest.TestCase):
    def test_puerto_inexistente(self):
        with self.assertRaises(lector.ErrorLectura) as cm:
            lector.medir(dict(lector.cargar_config("/no"), puerto="/dev/no-existe"))
        self.assertIn("no conectada", str(cm.exception))

    def test_respuesta_crc_malo(self):
        malo = bytes.fromhex("04030400000000ffff")
        self.assertIsNone(lector.validar_respuesta(malo, 2))

    def test_respuesta_buena(self):
        bueno = bytes.fromhex("0403040000000beef4")
        self.assertEqual(lector.validar_respuesta(bueno, 2), [0, 11])


def fds_abiertos():
    import os
    return len(os.listdir("/proc/self/fd"))


@SOLO_LINUX
class FallosDePuerto(unittest.TestCase):
    def test_no_es_tty_no_deja_fd_abierto(self):
        import tempfile
        with tempfile.NamedTemporaryFile() as f:
            antes = fds_abiertos()
            with self.assertRaises(lector.ErrorLectura):
                lector.medir(dict(lector.POR_DEFECTO, puerto=f.name))
            self.assertEqual(fds_abiertos(), antes)

    def test_directorio_como_puerto(self):
        with self.assertRaises(lector.ErrorLectura):
            lector.medir(dict(lector.POR_DEFECTO, puerto="/tmp"))

    def test_termios_error_a_mitad_de_lectura(self):
        import os, termios
        from unittest import mock
        r, w = os.pipe()
        os.close(w)
        antes = fds_abiertos()
        with mock.patch.object(lector, "_abrir", return_value=r), \
             mock.patch.object(lector, "_leer", side_effect=termios.error(5, "Input/output error")):
            with self.assertRaises(lector.ErrorLectura) as cm:
                lector.medir(dict(lector.POR_DEFECTO))
        self.assertIn("comunicación", str(cm.exception))
        self.assertEqual(fds_abiertos(), antes - 1)   # el fd r quedó cerrado


class ConfigTolerante(unittest.TestCase):
    def escribir(self, texto):
        import tempfile
        f = tempfile.NamedTemporaryFile("w", suffix=".ini", delete=False)
        f.write(texto)
        f.close()
        self.addCleanup(__import__("os").unlink, f.name)
        return f.name

    def test_conserva_lo_valido_y_avisa(self):
        ruta = self.escribir("[estacion]\npuerto = /dev/ttyUSB1\nquimica = litio\nbaudios = 1200\n")
        c, avisos = lector.cargar_config_tolerante(ruta)
        self.assertEqual(c["puerto"], "/dev/ttyUSB1")
        self.assertEqual(c["quimica"], "lifepo4")
        self.assertEqual(c["baudios"], 19200)
        self.assertEqual(len(avisos), 2)
        self.assertTrue(any("litio" in a for a in avisos))

    def test_intervalo_invalido(self):
        ruta = self.escribir("[estacion]\nintervalo = 0\n")
        with self.assertRaises(lector.ErrorLectura):
            lector.cargar_config(ruta)
        c, avisos = lector.cargar_config_tolerante(ruta)
        self.assertEqual(c["intervalo"], 10)
        self.assertEqual(len(avisos), 1)

    def test_capacidad(self):
        c, avisos = lector.cargar_config_tolerante(self.escribir("[estacion]\ncapacidad_ah = 100\n"))
        self.assertEqual((c["capacidad_ah"], avisos), (100.0, []))
        c, avisos = lector.cargar_config_tolerante(self.escribir("[estacion]\ncapacidad_ah = -3\n"))
        self.assertEqual((c["capacidad_ah"], len(avisos)), (0.0, 1))

    def test_numero_no_valido(self):
        ruta = self.escribir("[estacion]\nesclavo = cuatro\n")
        c, avisos = lector.cargar_config_tolerante(ruta)
        self.assertEqual(c["esclavo"], 4)
        self.assertEqual(len(avisos), 1)


@SOLO_LINUX
class Concurrencia(unittest.TestCase):
    def test_eagain_se_reintenta(self):
        from unittest import mock
        bueno = bytes.fromhex("0403040000000beef4")
        with mock.patch.object(lector.os, "write"), \
             mock.patch.object(lector.termios, "tcflush"), \
             mock.patch.object(lector.select, "select", return_value=([1], [], [])), \
             mock.patch.object(lector.os, "read", side_effect=[BlockingIOError(11, "EAGAIN"), bueno]):
            self.assertEqual(lector._leer(1, 4, 0, 2), [0, 11])

    def test_medir_bloquea_el_puerto(self):
        import os
        from unittest import mock
        r, w = os.pipe()
        os.close(w)
        with mock.patch.object(lector, "_abrir", return_value=r), \
             mock.patch.object(lector, "_leer", side_effect=lector.ErrorLectura("x")), \
             mock.patch.object(lector.fcntl, "flock") as flock:
            with self.assertRaises(lector.ErrorLectura):
                lector.medir(dict(lector.POR_DEFECTO))
        flock.assert_called_once_with(r, lector.fcntl.LOCK_EX)


if __name__ == "__main__":
    unittest.main()
