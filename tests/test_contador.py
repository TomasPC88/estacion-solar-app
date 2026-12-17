import json
import os
import tempfile
import unittest

from estacion_solar.contador import Contador, aplicar, V_LLENO

CAP = 100.0  # Ah


def lectura(pct_v=60, a=-5.0, v=26.2):
    """Lectura mínima como la devuelve lector.decodificar()."""
    return {"bateria_pct": pct_v, "bateria_a_fina": a, "bateria_v": v, "celdas": 8}


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        self.ruta = os.path.join(d, "contador.json")
        self.c = Contador(CAP, self.ruta)


class Inicio(Base):
    def test_parte_del_voltaje(self):
        r = self.c.actualizar(lectura(pct_v=60), ahora=1000)
        self.assertEqual(r, {"pct": 60, "calibrado": False})


class Cuenta(Base):
    def test_descarga_resta_ah(self):
        self.c.actualizar(lectura(pct_v=60, a=-10), ahora=0)
        for t in range(10, 361, 10):            # 10 A durante 6 min = 1 Ah
            r = self.c.actualizar(lectura(pct_v=60, a=-10), ahora=t)
        self.assertEqual(r["pct"], 59)
        self.assertAlmostEqual(self.c.ah, 59.0, places=3)

    def test_carga_suma_ah(self):
        self.c.actualizar(lectura(pct_v=50, a=20), ahora=0)
        r = self.c.actualizar(lectura(pct_v=50, a=20), ahora=180)   # 20 A · 3 min = 1 Ah
        self.assertAlmostEqual(self.c.ah, 51.0, places=3)
        self.assertEqual(r["pct"], 51)

    def test_ignora_saltos_de_voltaje(self):
        self.c.actualizar(lectura(pct_v=70, a=-5), ahora=0)
        vistos = [self.c.actualizar(lectura(pct_v=p, a=-5), ahora=10 * i)["pct"]
                  for i, p in enumerate([53, 70, 53, 82, 40, 70], start=1)]
        self.assertTrue(all(x == 70 for x in vistos), vistos)

    def test_corriente_absurda_no_cuenta(self):
        self.c.actualizar(lectura(pct_v=60, a=-5), ahora=0)
        r = self.c.actualizar(lectura(pct_v=60, a=2360.0), ahora=10)
        self.assertEqual(r["pct"], 60)
        self.assertAlmostEqual(self.c.ah, 60.0, places=6)

    def test_limites(self):
        self.c.actualizar(lectura(pct_v=99, a=50), ahora=0)
        r = self.c.actualizar(lectura(pct_v=99, a=50), ahora=590)
        self.assertEqual(r["pct"], 100)
        self.assertEqual(self.c.ah, CAP)


class Calibracion(Base):
    def test_lleno_con_corriente_baja(self):
        self.c.actualizar(lectura(pct_v=60), ahora=0)
        r = self.c.actualizar(lectura(pct_v=95, a=2.0, v=27.7), ahora=10)
        self.assertEqual(r, {"pct": 100, "calibrado": True})

    def test_no_calibra_con_carga_fuerte(self):
        self.c.actualizar(lectura(pct_v=60), ahora=0)
        r = self.c.actualizar(lectura(pct_v=95, a=30.0, v=27.7), ahora=10)
        self.assertFalse(r["calibrado"])
        self.assertLess(r["pct"], 100)

    def test_no_calibra_descargando(self):
        self.c.actualizar(lectura(pct_v=60), ahora=0)
        r = self.c.actualizar(lectura(pct_v=95, a=-1.0, v=27.7), ahora=10)
        self.assertFalse(r["calibrado"])


class Huecos(Base):
    def test_hueco_largo_vuelve_al_voltaje(self):
        self.c.actualizar(lectura(pct_v=60, a=2.0, v=27.7), ahora=0)   # calibrado a 100
        r = self.c.actualizar(lectura(pct_v=45), ahora=0 + 11 * 60)
        self.assertEqual(r, {"pct": 45, "calibrado": False})

    def test_tiempo_hacia_atras_no_suma(self):
        self.c.actualizar(lectura(pct_v=60, a=-10), ahora=1000)
        r = self.c.actualizar(lectura(pct_v=60, a=-10), ahora=900)
        self.assertEqual(r["pct"], 60)


class Persistencia(Base):
    def test_guarda_y_recupera(self):
        self.c.actualizar(lectura(pct_v=60, a=2.0, v=27.7), ahora=0)    # 100 %, calibrado
        self.c.actualizar(lectura(pct_v=60, a=-10), ahora=360)          # −1 Ah
        otro = Contador(CAP, self.ruta)
        r = otro.actualizar(lectura(pct_v=40, a=0.0), ahora=370)
        self.assertTrue(r["calibrado"])
        self.assertEqual(r["pct"], 99)

    def test_archivo_corrupto(self):
        with open(self.ruta, "w") as f:
            f.write("{no es json")
        r = Contador(CAP, self.ruta).actualizar(lectura(pct_v=55), ahora=0)
        self.assertEqual(r, {"pct": 55, "calibrado": False})

    def test_otra_capacidad_descarta_estado(self):
        self.c.actualizar(lectura(pct_v=60, a=2.0, v=27.7), ahora=0)
        r = Contador(50.0, self.ruta).actualizar(lectura(pct_v=40), ahora=10)
        self.assertEqual(r, {"pct": 40, "calibrado": False})

    def test_leer_sin_actualizar(self):
        self.c.actualizar(lectura(pct_v=60, a=2.0, v=27.7), ahora=0)
        self.assertEqual(Contador.leer_guardado(self.ruta, CAP, ahora=60), {"pct": 100, "calibrado": True})
        self.assertIsNone(Contador.leer_guardado(self.ruta, CAP, ahora=60 + 11 * 60))
        self.assertIsNone(Contador.leer_guardado("/no/existe.json", CAP, ahora=0))


class Aplicar(unittest.TestCase):
    def test_sustituye_el_porcentaje(self):
        d = dict(lectura(pct_v=53), estimacion_fiable=True)
        aplicar(d, {"pct": 70, "calibrado": False})
        self.assertEqual((d["bateria_pct"], d["bateria_pct_voltaje"], d["metodo"]), (70, 53, "contador"))
        self.assertIs(d["estimacion_fiable"], False)
        aplicar(d, {"pct": 71, "calibrado": True})
        self.assertIs(d["estimacion_fiable"], True)
        self.assertEqual(d["bateria_pct_voltaje"], 53)


class Plomo(unittest.TestCase):
    def test_umbral_de_lleno(self):
        ruta = os.path.join(tempfile.mkdtemp(), "c.json")
        c = Contador(CAP, ruta, v_lleno_celda=V_LLENO["plomo"])
        c.actualizar(lectura(pct_v=60), ahora=0)
        r = c.actualizar({"bateria_pct": 90, "bateria_a_fina": 1.0, "bateria_v": 28.3, "celdas": 12}, ahora=10)
        self.assertTrue(r["calibrado"])


if __name__ == "__main__":
    unittest.main()
