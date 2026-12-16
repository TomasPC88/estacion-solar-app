import os
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Dependencias(unittest.TestCase):
    def test_appindicator_primero(self):
        # apt instala la primera alternativa: en GNOME/KDE debe ser AppIndicator,
        # porque XApp sin su applet no muestra ningún icono.
        with open(os.path.join(RAIZ, "empaquetar.sh")) as f:
            self.assertIn("gir1.2-ayatanaappindicator3-0.1 | gir1.2-xapp-1.0", f.read())
