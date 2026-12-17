"""Punto de entrada de la app de Windows (pythonw, sin consola)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
from estacion_solar.app_windows import main  # noqa: E402

main()
