"""Importa a la memoria las conversaciones de Claude Code que ya existen en el computador.

Recorre ~/.claude/projects/**/*.jsonl (sin los subagentes), guarda lo que falte
con la misma lógica del hook y luego lo procesa por significado. Se puede
correr las veces que se quiera: lo ya guardado no se duplica.

Uso:  python -I $HOME/.claude/memoria/scripts/importar_historial.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import ahora, conectar, escribir_marca, guardar_titulo, log_error  # noqa: E402
from guardar_turno import marcar_tareas_guardadas, procesar, titulo_de_conversacion  # noqa: E402

PROYECTOS = Path.home() / ".claude" / "projects"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    archivos = sorted((p for p in PROYECTOS.rglob("*.jsonl") if "subagents" not in p.parts),
                      key=lambda p: p.stat().st_mtime)
    print(f"Conversaciones encontradas: {len(archivos)}")
    total = 0
    for p in archivos:
        try:
            n = procesar(str(p))
        except Exception:
            log_error(f"importar_historial: {p}")
            print(f"  ERROR en {p.name} (detalle en errores.log)")
            continue
        total += n
        if n:
            print(f"  +{n:4d}  {p.parent.name[-40:]}/{p.name[:8]}")
    print(f"Entradas nuevas: {total}")
    con = conectar()
    marcadas = marcar_tareas_guardadas(con)
    titulos = 0
    for p in archivos:   # títulos de la app, también de lo guardado antes de que existieran
        titulo = titulo_de_conversacion(str(p))
        if titulo:
            guardar_titulo(con, p.stem, titulo)
            titulos += 1
    con.close()
    print(f"Conversaciones con título: {titulos}")
    if marcadas:
        print(f"Mensajes de tareas programadas apartados: {marcadas}")
    if total:
        escribir_marca("ultimo_guardado.txt", f"{ahora()} · {total} entradas (importación)")

    try:
        import significado
        if significado.disponible():
            print("Procesando por significado…")
            con = conectar()
            n = significado.indexar_pendientes(
                con, avisar=lambda hechos, de: print(f"  {hechos}/{de} trozos", flush=True))
            con.close()
            print(f"Trozos nuevos: {n}")
    except Exception:
        log_error("importar_historial: significado")
        print("La búsqueda por significado falló (detalle en errores.log). "
              "Se reintenta sola en la próxima búsqueda.")


if __name__ == "__main__":
    main()
