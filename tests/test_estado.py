import os
import sys
import tempfile
import unittest

from estacion_solar import estado, presentacion

D = {"bateria_pct": 78, "estimacion_fiable": False, "metodo": "contador", "bateria_v": 27.3,
     "bateria_a": 39, "bateria_w": 1112, "paneles_v": 0.0, "salida_v": 119.9, "salida_hz": 60.0,
     "consumo_w": 136, "consumo_pct": 7, "estado": "con red (bypass)", "temperatura_c": 53}


class Filas(unittest.TestCase):
    def test_contenido(self):
        f = presentacion.filas(D)
        self.assertEqual([x[1] for x in f],
                         ["Batería", "Paneles", "Salida", "Consumo", "Estado", "Temperatura"])
        icono, _, texto = f[0]
        self.assertEqual(icono, "battery-level-70-charging-symbolic")
        self.assertEqual(texto, "≈78 % · 27,3 V · 39 A cargando · 1112 W")
        self.assertEqual(f[2][2], "119,9 V · 60,00 Hz")
        self.assertEqual(f[5][2], "53 °C")

    def test_vista_con_datos(self):
        v = presentacion.vista(D, None, ["aviso config"], "12:30:00", t=100.0)
        self.assertEqual((v["etiqueta"], v["icono"], v["t"], v["hora"]),
                         ("≈78 %", "battery-level-70-charging-symbolic", 100.0, "12:30:00"))
        self.assertEqual(v["nota"], "estimado hasta la primera carga completa")
        self.assertEqual(v["error"], "aviso config")
        self.assertEqual(v["nivel"], "bien")
        self.assertEqual(len(v["filas"]), 6)

    def test_vista_sin_datos(self):
        v = presentacion.vista(None, "Estación no conectada", [], None, t=5.0)
        self.assertEqual((v["etiqueta"], v["icono"], v["filas"], v["nivel"]),
                         ("sin datos", "battery-missing-symbolic", [], "sin"))
        self.assertEqual(v["error"], "Estación no conectada")


class Resumen(unittest.TestCase):
    def test_tres_lineas(self):
        self.assertEqual(presentacion.resumen(D), [
            "27,3 V · 39 A cargando",
            "Consumo 136 W · Paneles 0,0 V",
            "Con red (bypass) · 53 °C",
        ])

    def test_en_la_vista(self):
        v = presentacion.vista(D, None, [], "12:30:00", t=1.0)
        self.assertEqual((v["pct"], len(v["resumen"])), (78, 3))
        v = presentacion.vista(None, "x", [], None, t=1.0)
        self.assertEqual((v["pct"], v["resumen"]), (None, []))


class Archivo(unittest.TestCase):
    def setUp(self):
        self.ruta = os.path.join(tempfile.mkdtemp(), "sub", "estado.json")

    def test_escribe_y_lee(self):
        estado.escribir({"t": 100.0, "etiqueta": "60 %"}, self.ruta)
        self.assertEqual(estado.leer(self.ruta, ahora=130.0)["etiqueta"], "60 %")

    def test_viejo_o_ausente(self):
        estado.escribir({"t": 100.0}, self.ruta)
        self.assertIsNone(estado.leer(self.ruta, ahora=100.0 + estado.EDAD_MAXIMA + 1))
        self.assertIsNone(estado.leer("/no/existe.json", ahora=0))

    def test_corrupto(self):
        os.makedirs(os.path.dirname(self.ruta))
        with open(self.ruta, "w") as f:
            f.write("{roto")
        self.assertIsNone(estado.leer(self.ruta, ahora=0))

    @unittest.skipIf(sys.platform == "win32", "ruta de Linux")
    def test_ruta_en_runtime(self):
        os.environ["XDG_RUNTIME_DIR"] = "/run/user/1234"
        self.assertEqual(estado.ruta(), "/run/user/1234/estacion-solar/estado.json")


class AppletEnPanel(unittest.TestCase):
    def test_detecta(self):
        lista = ["panel1:right:3:network@cinnamon.org:12", "panel1:right:2:estacion-solar@tomaspc88:40"]
        self.assertTrue(estado.applet_en_panel(lista))
        self.assertFalse(estado.applet_en_panel(lista[:1]))
        self.assertFalse(estado.applet_en_panel([]))


if __name__ == "__main__":
    unittest.main()
