import os
import tempfile
import unittest

from estacion_solar import lector, servicio
from tests.test_lector import registros


def lectura(pct_v=60):
    d = lector.decodificar(*registros())
    d["bateria_pct"] = pct_v
    return d


class Ciclo(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.avisos_enviados = []
        self.config = dict(lector.POR_DEFECTO)

    def nuevo(self, capacidad=0.0, avisos=()):
        self.config["capacidad_ah"] = capacidad
        return servicio.Servicio(self.config, list(avisos), notificar=self.avisos_enviados.append,
                                 ruta_contador=os.path.join(self.dir, "c.json"),
                                 ruta_vista=os.path.join(self.dir, "v.json"))

    def test_escribe_la_vista(self):
        s = self.nuevo()
        v = s.ciclo(medir=lambda c: lectura(60), ahora=1000.0)
        self.assertEqual((v["etiqueta"], v["error"]), ("60 %", None))
        from estacion_solar import estado
        self.assertEqual(estado.leer(os.path.join(self.dir, "v.json"), ahora=1001.0)["etiqueta"], "60 %")

    def test_con_capacidad_usa_el_contador(self):
        s = self.nuevo(capacidad=100.0)
        v = s.ciclo(medir=lambda c: lectura(60), ahora=1000.0)
        self.assertEqual(v["datos"]["metodo"], "contador")

    def test_error_conserva_hora_anterior(self):
        s = self.nuevo()
        s.ciclo(medir=lambda c: lectura(60), ahora=1000.0)

        def falla(c):
            raise lector.ErrorLectura("Estación no conectada")
        v = s.ciclo(medir=falla, ahora=1010.0)
        self.assertEqual((v["etiqueta"], v["error"]), ("sin datos", "Estación no conectada"))
        self.assertTrue(v["hora"].endswith("(datos anteriores)"))

    def test_error_inesperado_no_mata(self):
        s = self.nuevo()
        v = s.ciclo(medir=lambda c: 1 / 0, ahora=1000.0)
        self.assertIn("Error inesperado", v["error"])

    def test_aviso_bajo_una_vez(self):
        s = self.nuevo()
        for p in (30, 19, 18):
            s.ciclo(medir=lambda c, p=p: lectura(p), ahora=1000.0)
        self.assertEqual(len(self.avisos_enviados), 1)
        self.assertIn("19 %", self.avisos_enviados[0])

    def test_avisos_de_configuracion(self):
        s = self.nuevo(avisos=["quimica mal"])
        v = s.ciclo(medir=lambda c: lectura(60), ahora=1000.0)
        self.assertEqual(v["error"], "quimica mal")


class UnaSolaInstancia(unittest.TestCase):
    def test_segunda_no_obtiene_el_cerrojo(self):
        ruta = os.path.join(tempfile.mkdtemp(), "servicio.lock")
        primero = servicio.tomar_cerrojo(ruta)
        self.assertIsNotNone(primero)
        self.assertIsNone(servicio.tomar_cerrojo(ruta))
        os.close(primero)
        self.assertIsNotNone(servicio.tomar_cerrojo(ruta))


if __name__ == "__main__":
    unittest.main()
