"""Actualiza las copias que se respaldan en GitHub.

Los comandos /recordar, /anotar, /entrevista y /terminado, las tareas programadas y los hooks viven fuera
de esta carpeta (en ~/.claude). Este script los copia aquí para que git los vea.
Córrelo antes de guardar cambios si editaste alguno de ellos.

Al copiar, cambia el nombre de la persona y las rutas de su computador por
marcas ({{NOMBRE}}, {{PYTHON}}, {{MEMORIA}}…; ver plantillas.py). Así lo que se
sube sirve para cualquier persona: instalar.py las vuelve a rellenar.

Uso:  python -I $HOME/.claude/memoria/scripts/actualizar_copias.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import MEM  # noqa: E402
from plantillas import recorrer, vaciar, valores  # noqa: E402

CLAUDE = Path.home() / ".claude"
SCRIPTS_DE_HOOKS = ("guardar_turno.py", "cargar_resumen.py")

COPIAS = {
    CLAUDE / "skills" / "recordar" / "SKILL.md": MEM / "skills" / "recordar" / "SKILL.md",
    CLAUDE / "skills" / "anotar" / "SKILL.md": MEM / "skills" / "anotar" / "SKILL.md",
    CLAUDE / "skills" / "entrevista" / "SKILL.md": MEM / "skills" / "entrevista" / "SKILL.md",
    CLAUDE / "skills" / "terminado" / "SKILL.md": MEM / "skills" / "terminado" / "SKILL.md",
    CLAUDE / "scheduled-tasks" / "memoria-sueno-semanal" / "SKILL.md":
        MEM / "tareas-programadas" / "memoria-sueno-semanal" / "SKILL.md",
    CLAUDE / "scheduled-tasks" / "memoria-estado-mensual" / "SKILL.md":
        MEM / "tareas-programadas" / "memoria-estado-mensual" / "SKILL.md",
}


def es_de_la_memoria(grupo) -> bool:
    return any(s in json.dumps(grupo) for s in SCRIPTS_DE_HOOKS)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    v = valores()
    if not v["NOMBRE"] or not v["PYTHON"]:
        print("Falta config.json con nombre y python: corre primero scripts/instalar.py.")
        sys.exit(1)

    for origen, destino in COPIAS.items():
        if not origen.exists():
            print(f"FALTA   {origen}")
            continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        texto = vaciar(origen.read_text(encoding="utf-8"), v)
        destino.write_bytes(texto.encode("utf-8"))
        print(f"copiado {destino.relative_to(MEM).as_posix()}")

    # De settings.json solo se copian cleanupPeriodDays y los hooks de la memoria: nada más.
    settings = json.loads((CLAUDE / "settings.json").read_text(encoding="utf-8-sig"))
    parte = {}
    if "cleanupPeriodDays" in settings:
        parte["cleanupPeriodDays"] = settings["cleanupPeriodDays"]
    hooks = {}
    for evento, grupos in (settings.get("hooks") or {}).items():
        propios = [g for g in grupos if es_de_la_memoria(g)]
        if propios:
            hooks[evento] = propios
    parte["hooks"] = recorrer(hooks, lambda t: vaciar(t, v))
    destino = MEM / "config" / "settings-memoria.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(parte, indent=2, ensure_ascii=False) + "\n",
                       encoding="utf-8", newline="\n")
    print(f"copiado {destino.relative_to(MEM).as_posix()}")


if __name__ == "__main__":
    main()
