"""Hook SessionStart: carga la memoria como contexto al abrir cada sesión.

resumen.md          = lo general: reglas para todo el trabajo, recordatorios (máx. 2.000).
rumbo.md            = hacia dónde va la persona: misión, metas, prioridades (máx. 1.500).
entidades/indice.md = índice de la wiki, una página por proyecto, persona o tema (máx. 1.500).
                      Solo se carga el índice; las páginas las lee Claude cuando hacen falta.
Cada uno se corta en su límite. Si la revisión rápida (estado.alertas_rapidas) encuentra
un problema, se agrega un aviso de una línea. Nunca bloquea a Claude: cualquier fallo queda
en errores.log y sale con 0.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import (ENTIDADES, INDICE, LIMITE_INDICE, LIMITE_RESUMEN,  # noqa: E402
                   LIMITE_RUMBO, MEM, NOMBRE, RESUMEN, RUMBO, ahora, escribir_marca,
                   leer_marca, leer_stdin, log_error)


def leer_cortado(archivo: Path, limite: int, que: str) -> str:
    """Lee un archivo y lo corta en el límite, con aviso si se pasó."""
    texto = archivo.read_text(encoding="utf-8").strip()
    if len(texto) <= limite:
        return texto
    miles = f"{limite:,}".replace(",", ".")   # 2000 -> 2.000
    return (texto[:limite] + f"\n\n(El {que} supera los {miles} caracteres y se cortó aquí. "
            f"Avísale a {NOMBRE} que conviene acortarlo.)")


def avisos(carga_anterior: str) -> list:
    try:
        import estado
        return estado.alertas_rapidas(carga_anterior)
    except Exception:
        log_error("cargar_resumen: alertas")
        return []


def main() -> None:
    try:
        origen = leer_stdin().get("source", "")
    except Exception:
        origen = ""
    if not RESUMEN.exists() and not RUMBO.exists():
        return

    partes = [
        f"## Memoria de {NOMBRE}\n"
        f"Contexto de fondo desde {MEM}: resumen (lo general), rumbo (sus metas) e índice de "
        "la wiki (una página por proyecto, persona o tema). Si se decide algo que sirva en otras "
        "sesiones, ofrece /anotar. Menciona en una línea, al final de tu primera respuesta, los "
        f"puntos de «Recordarle a {NOMBRE}». En tareas grandes usa /terminado. Antes de trabajar "
        f"en algo del índice, lee su página en {ENTIDADES}; si cambia algo, al cerrar reescribe su "
        "«Estado actual» y agrega una línea fechada con la fuente al final del «Registro» (nunca "
        "borres líneas), y avísalo. Si aparece un proyecto nuevo que va a seguir, ofrece crearle "
        "página (forma en _plantilla.md). No guardes datos sensibles ni claves."]
    if RESUMEN.exists():
        partes.append("### Resumen\n" + leer_cortado(RESUMEN, LIMITE_RESUMEN, "resumen"))
    if RUMBO.exists():
        partes.append("### Rumbo (úsalo para priorizar; no lo recites)\n"
                      + leer_cortado(RUMBO, LIMITE_RUMBO, "rumbo"))
    else:
        partes.append(f"(Todavía no hay rumbo.md con las metas de {NOMBRE}. Si habla de "
                      "sus metas o prioridades, menciónale una vez que /entrevista lo arma.)")
    if INDICE.exists():
        partes.append("### Índice de la wiki\n"
                      + leer_cortado(INDICE, LIMITE_INDICE, "índice de la wiki"))

    alertas = avisos(leer_marca("ultima_carga.txt"))
    salida = {"hookSpecificOutput": {"hookEventName": "SessionStart"}}
    if alertas:
        texto = "; ".join(alertas)
        partes.append(f"### Aviso de la memoria\nAlgo falla: {texto}. Díselo a {NOMBRE} en una "
                      "línea al inicio de tu primera respuesta y sugiérele correr "
                      "scripts/estado.py para ver el detalle.")
        salida["systemMessage"] = f"Memoria: {texto}. Detalle: scripts/estado.py"
    salida["hookSpecificOutput"]["additionalContext"] = "\n\n".join(partes)
    sys.stdout.buffer.write(json.dumps(salida, ensure_ascii=True).encode("ascii"))
    escribir_marca("ultima_carga.txt", f"{ahora()} · {origen or 'inicio'}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log_error("cargar_resumen")
    sys.exit(0)
