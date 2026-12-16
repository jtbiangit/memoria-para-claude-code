"""Cuenta los caracteres de resumen.md contra el límite de 2.000."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import LIMITE_RESUMEN, RESUMEN  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
largo = len(RESUMEN.read_text(encoding="utf-8").strip()) if RESUMEN.exists() else 0
estado = "OK" if largo <= LIMITE_RESUMEN else f"PASADO por {largo - LIMITE_RESUMEN}"
print(f"{largo} / {LIMITE_RESUMEN} caracteres · {estado}")
