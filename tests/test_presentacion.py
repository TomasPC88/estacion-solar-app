import unittest

from estacion_solar import presentacion as p


class Etiqueta(unittest.TestCase):
    def test_casos(self):
        self.assertEqual(p.etiqueta({"bateria_pct": 93, "estimacion_fiable": True}), "93 %")
        self.assertEqual(p.etiqueta({"bateria_pct": 95, "estimacion_fiable": False}), "≈95 %")
        self.assertEqual(p.etiqueta(None), "sin datos")


class Nivel(unittest.TestCase):
    def test_umbrales(self):
        self.assertEqual(p.nivel(40), "bien")
        self.assertEqual(p.nivel(39), "medio")
        self.assertEqual(p.nivel(20), "medio")
        self.assertEqual(p.nivel(19), "bajo")


class Avisos(unittest.TestCase):
    def test_un_aviso_por_cruce(self):
        a = p.Avisador()
        secuencia = [30, 19, 18, 21, 19, 26, 19]
        self.assertEqual([a.debe_avisar(x) for x in secuencia],
                         [False, True, False, False, False, False, True])

    def test_arranque_ya_bajo(self):
        self.assertTrue(p.Avisador().debe_avisar(10))


class Icono(unittest.TestCase):
    def test_nombre_del_tema(self):
        self.assertEqual(p.nombre_icono({"bateria_pct": 93, "bateria_a": -5}), "battery-level-90-symbolic")
        self.assertEqual(p.nombre_icono({"bateria_pct": 35, "bateria_a": 4}),
                         "battery-level-30-charging-symbolic")
        self.assertEqual(p.nombre_icono({"bateria_pct": 4, "bateria_a": 0}), "battery-level-0-symbolic")
        self.assertEqual(p.nombre_icono({"bateria_pct": 100, "bateria_a": 2}),
                         "battery-level-100-charged-symbolic")
        self.assertEqual(p.nombre_icono({"bateria_pct": 104, "bateria_a": -1}), "battery-level-100-symbolic")
        self.assertEqual(p.nombre_icono(None), "battery-missing-symbolic")


class TextoError(unittest.TestCase):
    def test_combina(self):
        self.assertIsNone(p.texto_error([], None))
        self.assertEqual(p.texto_error(["mal config"], None), "mal config")
        self.assertEqual(p.texto_error(["mal config"], "no responde"), "mal config\nno responde")


class NotaPorcentaje(unittest.TestCase):
    def test_casos(self):
        self.assertEqual(p.nota_porcentaje({"metodo": "contador", "estimacion_fiable": True}), "")
        self.assertEqual(p.nota_porcentaje({"metodo": "contador", "estimacion_fiable": False}),
                         "estimado hasta la primera carga completa")
        self.assertEqual(p.nota_porcentaje({"estimacion_fiable": True}), "")
        self.assertEqual(p.nota_porcentaje({"estimacion_fiable": False}), "aproximado mientras carga")


if __name__ == "__main__":
    unittest.main()
