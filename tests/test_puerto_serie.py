"""Lectura por el puerto COM de Windows, con un puerto simulado: se prueba también en Linux."""
import os
import re
import unittest

from estacion_solar import lector
from tests.test_lector import registros

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def respuesta(esclavo, valores):
    cuerpo = bytes([esclavo, 3, 2 * len(valores)]) + b"".join(v.to_bytes(2, "big") for v in valores)
    return cuerpo + lector.crc16(cuerpo)


class EquipoSimulado:
    """Hace de inversor: responde a peticiones de función 3 con los registros reales."""

    def __init__(self, fallos_apertura=0, error_apertura=lector.PuertoOcupado):
        inv, bat, car = registros()
        self.mapa = {}
        for base, valores in ((25201, inv), (25273, bat), (15201, car)):
            for i, v in enumerate(valores):
                self.mapa[base + i] = v
        self.fallos_apertura = fallos_apertura
        self.error_apertura = error_apertura
        self.aperturas = 0
        self.cerrados = 0
        equipo = self

        class Puerto:
            def __init__(self, puerto, baudios):
                equipo.aperturas += 1
                if equipo.aperturas <= equipo.fallos_apertura:
                    raise equipo.error_apertura(puerto)
                self.pendiente = b""

            def reset_input_buffer(self):
                self.pendiente = b""

            def write(self, trama):
                esclavo, _, hi, lo, _, n = trama[:6]
                reg = hi << 8 | lo
                self.pendiente = respuesta(esclavo, [equipo.mapa.get(reg + i, 0) for i in range(n)])

            def read(self, n):
                datos, self.pendiente = self.pendiente[:n], self.pendiente[n:]
                return datos

            def close(self):
                equipo.cerrados += 1

        self.abrir = Puerto


class ElegirPuerto(unittest.TestCase):
    def test_primero_conocido(self):
        lista = [("COM1", None, None), ("COM3", 0x046D, 0xC52B), ("COM5", 0x1A86, 0x7523)]
        self.assertEqual(lector.elegir_puerto(lista), "COM5")

    def test_ninguno(self):
        self.assertIsNone(lector.elegir_puerto([("COM1", None, None)]))

    def test_coincide_con_la_regla_udev(self):
        with open(os.path.join(RAIZ, "packaging", "70-estacion-solar.rules")) as f:
            pares = set(re.findall(r'idVendor}=="(\w+)", ATTRS{idProduct}=="(\w+)"', f.read()))
        self.assertEqual({(int(v, 16), int(p, 16)) for v, p in pares}, set(lector.ADAPTADORES))


class MedirSerie(unittest.TestCase):
    def config(self, **cambios):
        return dict(lector.POR_DEFECTO, **dict({"puerto": "COM5"}, **cambios))

    def test_lee_y_decodifica(self):
        eq = EquipoSimulado()
        d = lector.medir_serie(self.config(), eq.abrir, listar=lambda: [])
        self.assertEqual((d["bateria_v"], d["bateria_a"]), (26.5, -6))
        self.assertEqual(eq.cerrados, 1)

    def test_auto_busca_el_adaptador(self):
        eq = EquipoSimulado()
        d = lector.medir_serie(self.config(puerto="auto"), eq.abrir,
                               listar=lambda: [("COM7", 0x1A86, 0x7523)])
        self.assertEqual(d["salida_hz"], 60.0)

    def test_auto_sin_adaptador(self):
        with self.assertRaises(lector.ErrorLectura) as cm:
            lector.medir_serie(self.config(puerto="auto"), EquipoSimulado().abrir, listar=lambda: [])
        self.assertIn("no conectada", str(cm.exception))

    def test_puerto_ocupado_se_reintenta(self):
        eq = EquipoSimulado(fallos_apertura=2)
        d = lector.medir_serie(self.config(), eq.abrir, listar=lambda: [], espera=0)
        self.assertEqual(d["bateria_v"], 26.5)
        self.assertEqual(eq.aperturas, 3)

    def test_puerto_ocupado_siempre(self):
        with self.assertRaises(lector.ErrorLectura) as cm:
            lector.medir_serie(self.config(), EquipoSimulado(fallos_apertura=99).abrir, listar=lambda: [], espera=0)
        self.assertIn("ocupado", str(cm.exception))

    def test_puerto_inexistente(self):
        eq = EquipoSimulado(fallos_apertura=99, error_apertura=lector.PuertoInexistente)
        with self.assertRaises(lector.ErrorLectura) as cm:
            lector.medir_serie(self.config(), eq.abrir, listar=lambda: [], espera=0)
        self.assertIn("no conectada", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
