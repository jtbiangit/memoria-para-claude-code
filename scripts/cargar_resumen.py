"""Hook SessionStart: carga resumen.md y rumbo.md como contexto al abrir cada sesión.

resumen.md  = lo decidido y pendiente (máx. 2.000 caracteres).
rumbo.md    = hacia dónde va la persona: misión, metas, prioridades (máx. 1.500).
entidades/indice.md = índice de la wiki por proyecto, persona o tema (máx. 1.500).
              Solo se carga el índice; las páginas las lee Claude cuando hacen falta.
Cada uno se corta en su límite para que no crezcan sin control.
Nunca bloquea a Claude: cualquier fallo queda en errores.log y sale con 0.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import (DECISIONES, ENTIDADES, INDICE, LIMITE_INDICE,  # noqa: E402
                   LIMITE_RESUMEN, LIMITE_RUMBO, NOMBRE, PLANTILLA_PAGINA, RESUMEN,
                   RUMBO, ahora, escribir_marca, leer_stdin, log_error)


def leer_cortado(archivo: Path, limite: int, que: str) -> str:
    """Lee un archivo y lo corta en el límite, con aviso si se pasó."""
    texto = archivo.read_text(encoding="utf-8").strip()
    if len(texto) <= limite:
        return texto
    miles = f"{limite:,}".replace(",", ".")   # 2000 -> 2.000
    return (texto[:limite] + f"\n\n(El {que} supera los {miles} caracteres y se cortó aquí. "
            f"Avísale a {NOMBRE} que conviene acortarlo.)")


def main() -> None:
    try:
        origen = leer_stdin().get("source", "")
    except Exception:
        origen = ""
    if not RESUMEN.exists() and not RUMBO.exists():
        return

    partes = [
        f"## Memoria permanente de {NOMBRE}\n"
        f"Resumen cargado automáticamente desde {RESUMEN} (máximo 2.000 caracteres). "
        "Úsalo como contexto de fondo. Si en esta conversación se toma una decisión "
        "importante o se acuerda algo que valga la pena recordar en otras sesiones, "
        "ofrece anotarla con /anotar (queda en el resumen y en el registro permanente "
        f"{DECISIONES.name}). "
        f"Si la sección «Recordarle a {NOMBRE}» tiene puntos, menciónalos en una sola "
        "línea al final de tu primera respuesta de la sesión. "
        "En tareas grandes (varios archivos, varios pasos o un entregable para otras "
        "personas), usa la skill terminado: al empezar define 3 a 5 criterios "
        "comprobables y, al final, revisa cada uno con evidencia antes de decir que está listo."]
    if RESUMEN.exists():
        partes.append(leer_cortado(RESUMEN, LIMITE_RESUMEN, "resumen"))
    if RUMBO.exists():
        partes.append(
            f"## Rumbo de {NOMBRE}\n"
            f"Cargado desde {RUMBO}: hacia dónde va {NOMBRE}. Úsalo para priorizar, "
            "para orientar propuestas y entregables y para notar cuando algo se aleja "
            "de sus metas. No lo recites si no te lo piden.\n\n"
            + leer_cortado(RUMBO, LIMITE_RUMBO, "rumbo"))
    else:
        partes.append(f"(Todavía no hay rumbo.md con las metas de {NOMBRE}. Si habla de "
                      "sus metas o prioridades, menciónale una vez que /entrevista lo arma.)")

    if INDICE.exists():
        partes.append(
            f"## Wiki de {NOMBRE}\n"
            f"Índice cargado desde {INDICE}. Cada línea apunta a una página de {ENTIDADES} "
            "con dos partes: «Estado actual» (lo vigente) y «Registro» (el historial, donde "
            "solo se agregan líneas al final). Si la conversación toca un proyecto, persona "
            "o tema del índice, lee su página antes de responder o de trabajar en eso. "
            "Si en la sesión cambia algo de esa página (un avance, una fecha, un acuerdo, un "
            "pendiente cumplido), al cerrar la tarea reescribe su «Estado actual», agrega una "
            "línea fechada al final del «Registro» con la fuente y cambia la fecha de "
            "«Actualizado»; avísalo en una línea. Nunca borres líneas del registro. Si aparece "
            "un proyecto, persona o tema nuevo que va a seguir, ofrece crearle una página "
            f"(forma en {PLANTILLA_PAGINA.name}) y su línea en el índice. No guardes datos "
            "personales sensibles (RUT, teléfonos, direcciones, salud) ni claves.\n\n"
            + leer_cortado(INDICE, LIMITE_INDICE, "índice de la wiki"))

    salida = {"hookSpecificOutput": {"hookEventName": "SessionStart",
                                     "additionalContext": "\n\n".join(partes)}}
    sys.stdout.buffer.write(json.dumps(salida, ensure_ascii=True).encode("ascii"))
    escribir_marca("ultima_carga.txt", f"{ahora()} · {origen or 'inicio'}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log_error("cargar_resumen")
    sys.exit(0)
