"""Hook SessionStart: carga resumen.md como contexto al abrir cada sesión.

Se corta en 2.000 caracteres para que el resumen no crezca sin control.
Nunca bloquea a Claude: cualquier fallo queda en errores.log y sale con 0.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import (LIMITE_RESUMEN, NOMBRE, RESUMEN, ahora,  # noqa: E402
                   escribir_marca, leer_stdin, log_error)


def main() -> None:
    try:
        origen = leer_stdin().get("source", "")
    except Exception:
        origen = ""
    if not RESUMEN.exists():
        return
    texto = RESUMEN.read_text(encoding="utf-8").strip()
    aviso = ""
    if len(texto) > LIMITE_RESUMEN:
        texto = texto[:LIMITE_RESUMEN]
        aviso = ("\n\n(El resumen supera los 2.000 caracteres y se cortó aquí. "
                 f"Avísale a {NOMBRE} que conviene limpiarlo.)")
    contexto = (
        f"## Memoria permanente de {NOMBRE}\n"
        f"Resumen cargado automáticamente desde {RESUMEN} (máximo 2.000 caracteres). "
        "Úsalo como contexto de fondo. Si en esta conversación se toma una decisión "
        "importante o se acuerda algo que valga la pena recordar en otras sesiones, "
        "ofrece agregarlo al resumen y mantenlo bajo 2.000 caracteres. "
        f"Si la sección «Recordarle a {NOMBRE}» tiene puntos, menciónalos en una sola "
        "línea al final de tu primera respuesta de la sesión.\n\n"
        + texto + aviso)
    salida = {"hookSpecificOutput": {"hookEventName": "SessionStart",
                                     "additionalContext": contexto}}
    sys.stdout.buffer.write(json.dumps(salida, ensure_ascii=True).encode("ascii"))
    escribir_marca("ultima_carga.txt", f"{ahora()} · {origen or 'inicio'}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log_error("cargar_resumen")
    sys.exit(0)
