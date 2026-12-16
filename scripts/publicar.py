"""Publica en GitHub los cambios del código de la memoria, en un solo paso.

Uso:
  python -I $HOME/.claude/memoria/scripts/publicar.py
      Trae las copias al día y muestra qué cambió. No sube nada.
  python -I $HOME/.claude/memoria/scripts/publicar.py "Qué cambié, en pocas palabras"
      Además revisa que no se suba nada personal y, si todo está limpio, hace commit y
      push al repositorio (origin).

Las copias: los comandos (/recordar, /anotar…), las tareas programadas y los hooks viven
fuera de esta carpeta (en ~/.claude). Este script los copia aquí cambiando el nombre de
la persona y las rutas de su computador por marcas ({{NOMBRE}}, {{PYTHON}}, {{MEMORIA}}…;
ver plantillas.py), para que lo que se sube sirva para cualquiera. instalar.py las vuelve
a rellenar.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import COMANDOS, MEM, SCRIPTS_DE_HOOKS, TAREAS  # noqa: E402
from plantillas import recorrer, vaciar, valores  # noqa: E402

CLAUDE = Path.home() / ".claude"
COPIAS = {CLAUDE / "skills" / n / "SKILL.md": MEM / "skills" / n / "SKILL.md" for n in COMANDOS}
COPIAS.update({CLAUDE / "scheduled-tasks" / tid / "SKILL.md":
               MEM / "tareas-programadas" / tid / "SKILL.md" for tid, *_ in TAREAS})
RE_CORREO = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
RE_RUT = re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b")


def git(*args, revisar=True) -> str:
    r = subprocess.run(["git", "-C", str(MEM), *args], capture_output=True, text=True,
                       encoding="utf-8")
    if revisar and r.returncode != 0:
        print(r.stdout + r.stderr)
        raise SystemExit(f"Falló: git {' '.join(args)}")
    return r.stdout


def copiar(v: dict) -> None:
    for origen, destino in COPIAS.items():
        if not origen.exists():
            print(f"FALTA   {origen}")
            continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        texto = vaciar(origen.read_text(encoding="utf-8"), v).rstrip("\n") + "\n"
        destino.write_bytes(texto.encode("utf-8"))
        print(f"copiado {destino.relative_to(MEM).as_posix()}")

    # De settings.json solo se copian cleanupPeriodDays y los hooks de la memoria: nada más.
    settings = json.loads((CLAUDE / "settings.json").read_text(encoding="utf-8-sig"))
    parte = {}
    if "cleanupPeriodDays" in settings:
        parte["cleanupPeriodDays"] = settings["cleanupPeriodDays"]
    hooks = {}
    for evento, grupos in (settings.get("hooks") or {}).items():
        propios = [g for g in grupos if any(s in json.dumps(g) for s in SCRIPTS_DE_HOOKS)]
        if propios:
            hooks[evento] = propios
    parte["hooks"] = recorrer(hooks, lambda t: vaciar(t, v))
    destino = MEM / "config" / "settings-memoria.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(parte, indent=2, ensure_ascii=False) + "\n",
                       encoding="utf-8", newline="\n")
    print(f"copiado {destino.relative_to(MEM).as_posix()}")


def datos_personales(v: dict) -> list:
    """Busca en lo que se va a subir el nombre de la persona, sus rutas, correos y RUT."""
    casa = str(Path.home())
    bash = "/" + casa[0].lower() + casa[2:].replace("\\", "/")   # /c/Users/… (Git Bash)
    buscados = [v["NOMBRE"], casa, casa.replace("\\", "/"), bash, v["PYTHON"]]
    hallazgos = []
    for nombre in git("diff", "--cached", "--name-only").splitlines():
        archivo = MEM / nombre
        if not archivo.is_file():
            continue
        try:
            texto = archivo.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for n, linea in enumerate(texto.splitlines(), 1):
            if any(b and b in linea for b in buscados) or RE_CORREO.search(linea) \
                    or RE_RUT.search(linea):
                hallazgos.append(f"{nombre}:{n}: {linea.strip()[:100]}")
    return hallazgos


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    v = valores()
    if not v["NOMBRE"] or not v["PYTHON"]:
        sys.exit("Falta config.json con nombre y python: corre primero scripts/instalar.py.")
    copiar(v)
    cambios = git("status", "--short")
    print("\nCambios:\n" + (cambios or "(ninguno)\n"))
    if len(sys.argv) < 2:
        print('Para subirlos: publicar.py "Qué cambié, en pocas palabras"')
        return
    if not cambios:
        return
    git("add", "-A")
    hallazgos = datos_personales(v)
    if hallazgos:
        git("reset", "-q")
        print("NO SE SUBIÓ NADA. Esto parece personal y no debe ir a GitHub (el repositorio es público):")
        for h in hallazgos:
            print(f"  {h}")
        sys.exit(1)
    git("commit", "-q", "-m", sys.argv[1])
    git("push", "-q", "origin", "HEAD")
    print("Subido a origin: " + git("log", "--oneline", "-1"))


if __name__ == "__main__":
    main()
