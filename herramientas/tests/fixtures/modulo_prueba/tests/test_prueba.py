import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from prueba import saludo


def test_saludo():
    assert saludo() == "hola"
