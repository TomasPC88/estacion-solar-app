import sys
import unittest

from estacion_solar import presentacion as p


def vista(pct, nivel="bien"):
    return {"pct": pct, "nivel": nivel}


class Diseno(unittest.TestCase):
    def test_dos_cifras(self):
        self.assertEqual(p.diseno_icono(vista(88)), {"fondo": p.COLORES["bien"], "texto": "88", "letra": 0.68})

    def test_cien_mas_pequeno(self):
        d = p.diseno_icono(vista(100))
        self.assertEqual(d["texto"], "100")
        self.assertLess(d["letra"], 0.68)

    def test_una_cifra_y_color(self):
        self.assertEqual(p.diseno_icono(vista(7, "bajo")), {"fondo": p.COLORES["bajo"], "texto": "7", "letra": 0.68})

    def test_sin_datos(self):
        self.assertEqual(p.diseno_icono(None), {"fondo": p.COLORES["sin"], "texto": "?", "letra": 0.68})

    def test_limita_rango(self):
        self.assertEqual(p.diseno_icono(vista(104))["texto"], "100")


@unittest.skipUnless(sys.platform == "win32", "solo en Windows")
class DibujoGDI(unittest.TestCase):
    def test_pixeles(self):
        from estacion_solar.win32 import icono
        tam = 32
        px = icono.dibujar_pixeles({"fondo": "#2ecc71", "texto": "88", "letra": 0.68}, tam)
        self.assertEqual(len(px), tam * tam * 4)

        def pixel(x, y):
            i = (y * tam + x) * 4
            b, g, r, a = px[i:i + 4]
            return r, g, b, a
        self.assertEqual(pixel(2, tam // 2), (0x2e, 0xcc, 0x71, 255))   # fondo en el borde
        self.assertEqual(pixel(0, 0)[3], 0)                                # esquina transparente
        blancos = sum(1 for y in range(tam) for x in range(tam) if pixel(x, y)[:3] == (255, 255, 255))
        self.assertGreater(blancos, 10)                                    # hay número dibujado

    def test_sin_fugas_gdi(self):
        import ctypes
        from estacion_solar.win32 import icono
        u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        u32.GetGuiResources.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        proceso = k32.GetCurrentProcess()
        antes = u32.GetGuiResources(proceso, 0)   # GR_GDIOBJECTS
        for i in range(2000):
            h = icono.crear_hicon({"fondo": "#2ecc71", "texto": str(i % 100), "letra": 0.68}, 32)
            icono.destruir(h)
        self.assertLess(u32.GetGuiResources(proceso, 0) - antes, 10)

    def test_fallo_de_dibujo_es_un_error_controlado(self):
        from estacion_solar.win32 import icono
        with self.assertRaises(OSError):
            icono.crear_hicon({"fondo": "#2ecc71", "texto": "1", "letra": 0.68}, 0)

    def test_hicon(self):
        from estacion_solar.win32 import icono
        h = icono.crear_hicon({"fondo": "#e74c3c", "texto": "7", "letra": 0.68}, 24)
        self.assertTrue(h)
        icono.destruir(h)


if __name__ == "__main__":
    unittest.main()
