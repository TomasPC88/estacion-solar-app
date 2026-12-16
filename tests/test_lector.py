import unittest

from estacion_solar import lector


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

    def test_cargando(self):
        d = lector.decodificar(*registros(r25276=6))
        self.assertEqual(d["bateria_a"], 6)
        self.assertIs(d["estimacion_fiable"], False)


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
    def test_valores_por_defecto(self):
        c = lector.cargar_config("/ruta/que/no/existe.ini")
        self.assertEqual(c, {"puerto": "/dev/ttyUSB0", "esclavo": 4, "baudios": 19200,
                             "quimica": "lifepo4", "r_interna": 0.02, "intervalo": 10})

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


if __name__ == "__main__":
    unittest.main()
