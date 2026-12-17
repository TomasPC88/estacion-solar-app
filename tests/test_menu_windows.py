import unittest

from estacion_solar import presentacion as p
from tests.test_estado import D

V = p.vista(D, None, [], "12:30:00", t=1.0)


class MenuWindows(unittest.TestCase):
    def test_filas_grises_y_acciones(self):
        m = p.menu_windows(V, autoarranque=True)
        self.assertEqual(m[0], (None, "Batería: ≈78 % · 27,3 V · 39 A cargando · 1112 W", "gris"))
        self.assertEqual(len([x for x in m if x[2] == "gris"]), 8)   # 6 datos + nota + hora
        self.assertIn((p.ID_AUTOARRANQUE, "Iniciar con Windows", "marcado"), m)
        self.assertEqual(m[-1], (p.ID_SALIR, "Salir", ""))
        self.assertIn((None, "", "separador"), m)

    def test_autoarranque_desmarcado(self):
        self.assertIn((p.ID_AUTOARRANQUE, "Iniciar con Windows", ""), p.menu_windows(V, autoarranque=False))

    def test_sin_datos(self):
        m = p.menu_windows(None, autoarranque=False)
        self.assertEqual(m[0], (None, "Sin datos de la estación", "gris"))

    def test_error_en_el_menu(self):
        v = p.vista(None, "COM5 está ocupado por otro programa", [], None, t=1.0)
        self.assertIn((None, "COM5 está ocupado por otro programa", "gris"), p.menu_windows(v, False))


class Textos(unittest.TestCase):
    def test_tooltip_corto(self):
        t = p.tooltip(V)
        self.assertEqual(t, "Estación solar: ≈78 % · 27,3 V · 39 A cargando")
        self.assertLessEqual(len(p.tooltip(dict(V, etiqueta="x" * 300))), 127)
        self.assertEqual(p.tooltip(None), "Estación solar: sin datos")

    def test_aviso_clic(self):
        titulo, cuerpo = p.aviso_clic(V)
        self.assertEqual(titulo, "Estación solar ≈78 %")
        self.assertEqual(cuerpo, "\n".join(V["resumen"]))
        self.assertEqual(p.aviso_clic(None), ("Estación solar", "Sin datos de la estación"))


if __name__ == "__main__":
    unittest.main()
