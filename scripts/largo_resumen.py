"""Cuenta los caracteres de resumen.md (límite 2.000) y de rumbo.md (límite 1.500).

Uso:  largo_resumen.py           -> resumen.md
      largo_resumen.py --rumbo   -> rumbo.md
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import LIMITE_RESUMEN, LIMITE_RUMBO, RESUMEN, RUMBO  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
archivo, limite = (RUMBO, LIMITE_RUMBO) if "--rumbo" in sys.argv else (RESUMEN, LIMITE_RESUMEN)
largo = len(archivo.read_text(encoding="utf-8").strip()) if archivo.exists() else 0
estado = "OK" if largo <= limite else f"PASADO por {largo - limite}"
print(f"{archivo.name}: {largo} / {limite} caracteres · {estado}")
