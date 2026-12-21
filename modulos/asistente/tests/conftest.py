"""El asistente importa el paquete k2asist, que vive en el módulo vigilante (su dependencia obligatoria)."""
import os
import sys

VIGILANTE = os.path.join(os.path.dirname(__file__), "..", "..", "vigilante")
if os.path.isdir(VIGILANTE) and VIGILANTE not in sys.path:
    sys.path.insert(0, os.path.abspath(VIGILANTE))
