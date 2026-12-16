r"""Instala la memoria de Claude Code en este computador, para una persona.

Uso (en PowerShell):
  python -I $HOME\.claude\memoria\scripts\instalar.py
  python -I $HOME\.claude\memoria\scripts\instalar.py --nombre "Ana María" --importar

Qué hace, en orden:
  1. Revisa que esta carpeta esté en ~/.claude/memoria.
  2. Pide el nombre de la persona (o lo toma de --nombre) y lo guarda en config.json.
  3. Instala los paquetes de requirements.txt.
  4. Baja a modelos/ el modelo para buscar por significado (~240 MB, una sola vez).
  5. Crea el índice, resumen.md, decisiones.md y la wiki (entidades/), si no existen.
  6. Si la persona quiere, importa las conversaciones de Claude Code que ya tiene.
  7. Copia /recordar, /anotar, /entrevista y /terminado a ~/.claude/skills/ con su
     nombre y sus rutas.
  8. Agrega los hooks y cleanupPeriodDays a ~/.claude/settings.json sin borrar
     nada de lo que ya hay.
  9. Deja listo el texto para crear las dos tareas programadas en la app de Claude.

Se puede correr las veces que se quiera: no duplica nada ni borra la memoria.
Antes de cambiar un archivo que ya existía, guarda una copia en estado/respaldos/.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from comun import (CONFIG, DECISIONES, ENTIDADES, ESTADO, INDICE, MEM,  # noqa: E402
                   PLANTILLA_PAGINA, RESUMEN, conectar, leer_config)
from plantillas import recorrer, rellenar, valores  # noqa: E402

CLAUDE = Path.home() / ".claude"
SETTINGS = CLAUDE / "settings.json"
RESPALDOS = ESTADO / "respaldos"
TEXTO_TAREAS = MEM / "tareas-para-crear.txt"
SELLO = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
SCRIPTS_DE_HOOKS = ("guardar_turno.py", "cargar_resumen.py")
TAREAS = [  # (identificador, título, cron, cuándo)
    ("memoria-sueno-semanal", "Memoria: sueño semanal", "0 16 * * 5",
     "todos los viernes a las 16:00"),
    ("memoria-estado-mensual", "Memoria: revisión mensual de estado", "0 9 1 * *",
     "el día 1 de cada mes a las 9:00"),
]
TOTAL = 9
problemas = []


# ---------------------------------------------------------------- utilidades

def paso(n: int, texto: str) -> None:
    print(f"\n[{n}/{TOTAL}] {texto}", flush=True)


def ok(texto: str) -> None:
    print(f"      ok   {texto}", flush=True)


def ojo(texto: str) -> None:
    print(f"      OJO  {texto}", flush=True)
    problemas.append(texto)


def preguntar(texto: str) -> str | None:
    """input() que devuelve None si nadie puede contestar (por ejemplo, si lo corre Claude)."""
    try:
        return input(f"      {texto}").strip()
    except EOFError:
        print()
        return None


def respaldar(archivo: Path) -> Path:
    RESPALDOS.mkdir(parents=True, exist_ok=True)
    try:
        nombre = "_".join(archivo.relative_to(CLAUDE).parts)
    except ValueError:
        nombre = archivo.name
    destino = RESPALDOS / f"{SELLO}_{nombre}"
    shutil.copy2(archivo, destino)
    return destino


def escribir_si_cambia(archivo: Path, texto: str, respaldo: bool = True) -> str:
    """Escribe solo si el contenido cambió. Devuelve 'creado', 'actualizado' o 'igual'."""
    datos = texto.encode("utf-8")
    if archivo.exists():
        if archivo.read_text(encoding="utf-8-sig").encode("utf-8") == datos:
            return "igual"
        if respaldo:
            respaldar(archivo)
        archivo.write_bytes(datos)
        return "actualizado"
    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_bytes(datos)
    return "creado"


def python_aislado(codigo: str, *args: str, mostrar: bool = False) -> bool:
    """Corre código con este Python en modo aislado (-I), igual que los hooks."""
    env = dict(os.environ, HF_HUB_DISABLE_SYMLINKS_WARNING="1", HF_HUB_DISABLE_TELEMETRY="1",
               HF_HUB_VERBOSITY="error")
    r = subprocess.run([sys.executable, "-I", "-c", codigo, *args], env=env,
                       capture_output=not mostrar)
    return r.returncode == 0


# ---------------------------------------------------------------- pasos

def revisar_carpeta() -> None:
    paso(1, "Revisando la carpeta")
    if sys.version_info < (3, 9):
        print("      Este Python es muy antiguo. Instala Python 3.11: winget install Python.Python.3.11")
        sys.exit(1)
    aqui = os.path.normcase(str(AQUI.parent.resolve()))
    if aqui != os.path.normcase(str(MEM.resolve())):
        print(f"      Esta carpeta está en  {AQUI.parent}")
        print(f"      pero tiene que estar en {MEM}")
        print("      Muévela ahí (la carpeta se tiene que llamar 'memoria') y vuelve a correr esto.")
        sys.exit(1)
    ok(f"La memoria vive en {MEM}")


def pedir_nombre(args, config: dict) -> str:
    paso(2, "Tu nombre")
    actual = str(config.get("nombre") or "").strip()
    nombre = (args.nombre or "").strip()
    while True:
        if not nombre:
            sugerido = f" [Enter = {actual}]" if actual else ""
            respuesta = preguntar(f"¿Cómo te llamas? Claude te va a nombrar así{sugerido}: ")
            if respuesta is None:          # no hay quién conteste
                if actual:
                    nombre = actual
                else:
                    print('      Falta el nombre. Córrelo así: instalar.py --nombre "Tu nombre"')
                    sys.exit(1)
            else:
                nombre = respuesta or actual
        if nombre and len(nombre) <= 60 and re.fullmatch(r"[\w .'\-]+", nombre):
            break
        print("      Usa solo letras, espacios, puntos o guiones (máximo 60 caracteres).")
        if args.nombre:
            sys.exit(1)
        nombre = ""
    config["nombre"] = nombre
    config["python"] = Path(sys.executable).as_posix()
    guardar_config(config)
    ok(f"Nombre: {nombre}  (guardado en {CONFIG.name})")
    return nombre


def guardar_config(config: dict) -> None:
    orden = ["nombre", "python", "memoria_desde"]
    datos = {k: config[k] for k in orden if k in config}
    datos.update({k: x for k, x in config.items() if k not in datos})
    escribir_si_cambia(CONFIG, json.dumps(datos, indent=2, ensure_ascii=False) + "\n",
                       respaldo=False)


def instalar_paquetes() -> bool:
    paso(3, "Instalando los paquetes de Python (puede tardar unos minutos)")
    r = subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                        "-r", str(MEM / "requirements.txt")])
    if r.returncode != 0:
        ojo("No se pudieron instalar los paquetes (¿hay internet?). "
            "La búsqueda por significado no va a funcionar hasta que corras esto de nuevo.")
        return False
    if not python_aislado("import fastembed, numpy"):
        ojo("Los paquetes quedaron instalados en un lugar que la memoria no ve "
            "(pasa cuando Python se instaló 'para todos los usuarios'). Solución: desinstala "
            "Python, instálalo de nuevo con 'winget install Python.Python.3.11' y vuelve a "
            "correr este script.")
        return False
    ok("Paquetes instalados")
    return True


PRUEBA_MODELO = ("import sys; sys.path.insert(0, sys.argv[1]); import significado; "
                 "assert significado.disponible(); significado.vectores(['prueba'])")
BAJAR_MODELO = ("import sys; sys.path.insert(0, sys.argv[1]); from comun import MODELO, MODELOS; "
                "from fastembed import TextEmbedding; TextEmbedding(MODELO, cache_dir=str(MODELOS))")


def bajar_modelo(paquetes_ok: bool) -> None:
    paso(4, "Modelo para buscar por significado (~240 MB, una sola vez)")
    if not paquetes_ok:
        ojo("Se saltó el modelo porque faltan los paquetes del paso 3.")
        return
    if python_aislado(PRUEBA_MODELO, str(AQUI)):
        ok("El modelo ya estaba y funciona")
        return
    print("      Bajando el modelo…", flush=True)
    python_aislado(BAJAR_MODELO, str(AQUI), mostrar=True)
    if python_aislado(PRUEBA_MODELO, str(AQUI)):
        ok("Modelo listo. Desde ahora funciona sin internet")
    else:
        ojo("No se pudo bajar el modelo (¿hay internet?). Corre este script de nuevo más tarde. "
            "Mientras tanto /recordar busca solo por palabra clave.")


def crear_indice_y_resumen(nombre: str) -> None:
    paso(5, "Índice de búsqueda, resumen, registro de decisiones y wiki")
    try:
        conectar().close()
    except Exception as e:
        print(f"      No se pudo crear el índice ({e}). Este Python no sirve para la memoria:")
        print("      instala Python 3.11 con 'winget install Python.Python.3.11' y vuelve a intentarlo.")
        sys.exit(1)
    ok("Índice listo (memoria.db)")
    hoy = dt.date.today().isoformat()
    if DECISIONES.exists():
        ok("decisiones.md ya existía: no se tocó")
    else:
        DECISIONES.write_text(
            f"# Registro de decisiones · {nombre}\n"
            "Registro permanente: solo se agregan líneas al final, nunca se borran ni se editan.\n"
            "Si una decisión cambia, se agrega una línea nueva que dice a cuál reemplaza.\n"
            "Formato: - AAAA-MM-DD · Tema: qué se decidió. Por qué: … (si se sabe)\n\n"
            f"- {hoy} · Memoria de Claude Code: instalada. /anotar registra aquí cada decisión "
            "para siempre; el resumen se poda cada semana, este archivo no.\n",
            encoding="utf-8", newline="\n")
        ok("decisiones.md creado (registro permanente de decisiones)")
    crear_wiki(nombre)
    if RESUMEN.exists():
        ok("resumen.md ya existía: no se tocó")
        return
    RESUMEN.write_text(
        f"# Resumen de memoria · {nombre}\n"
        "Solo lo importante (decisiones, acuerdos, pendientes). Máximo 2.000 caracteres.\n\n"
        "## Decisiones\n"
        f"- {hoy}: Instalé la memoria de Claude Code: guarda cada conversación, "
        "/recordar busca en ellas y /anotar agrega líneas a este resumen.\n",
        encoding="utf-8", newline="\n")
    ok("resumen.md creado. Se carga al abrir cada sesión de Claude Code")


def crear_wiki(nombre: str) -> None:
    """Crea entidades/ con su índice y la plantilla de página. Nunca pisa lo que ya hay."""
    ENTIDADES.mkdir(parents=True, exist_ok=True)
    if not PLANTILLA_PAGINA.exists():
        PLANTILLA_PAGINA.write_text(
            "# Nombre de la página\n"
            "Tipo: proyecto | persona | área | tema · Carpeta o enlace: (si hay) · "
            "Actualizado: AAAA-MM-DD\n\n"
            "## Estado actual\n"
            "Lo vigente hoy. Se reescribe cuando algo cambia: qué es, en qué está, qué sigue "
            "y quién participa.\n- …\n\n"
            "## Registro\n"
            "Historial. Solo se agregan líneas al final; nunca se borran ni se editan.\n"
            "Formato: - AAAA-MM-DD · qué pasó o cambió (fuente: archivo o conversación)\n",
            encoding="utf-8", newline="\n")
    if INDICE.exists():
        ok("Wiki (entidades/indice.md) ya existía: no se tocó")
        return
    INDICE.write_text(
        f"# Índice de la wiki · {nombre}\n"
        "Una línea por página. Formato: - [Nombre](archivo.md) · estado (activo, pausado o "
        "cerrado) · de qué se trata. Máximo 1.500 caracteres.\n\n"
        "## Proyectos\n\n## Personas\n\n## Áreas y temas\n",
        encoding="utf-8", newline="\n")
    ok("Wiki creada en entidades/: el índice se carga al abrir cada sesión y Claude "
       "agrega páginas a medida que aparecen proyectos")


def importar(args, config: dict) -> None:
    paso(6, "Conversaciones que ya tienes en Claude Code")
    quiere = args.importar
    if quiere is None:
        r = preguntar("¿Agrego a la memoria las conversaciones de Claude Code que ya hay "
                      "en este computador? [S/n]: ")
        quiere = r is None or r.lower() not in ("n", "no")
    if quiere:
        import importar_historial
        importar_historial.main()
        ok("Conversaciones importadas")
    else:
        ok("No se importó nada. Puedes hacerlo después con scripts/importar_historial.py")

    # Desde qué fecha tiene conversaciones la memoria (lo dice /recordar).
    con = conectar()
    minimo = con.execute("SELECT MIN(ts) FROM turnos").fetchone()[0]
    con.close()
    fechas = [dt.date.today()]
    if minimo:
        fechas.append(dt.date.fromisoformat(minimo[:10]))
    try:
        fechas.append(dt.datetime.strptime(config.get("memoria_desde", ""), "%d-%m-%Y").date())
    except ValueError:
        pass
    config["memoria_desde"] = min(fechas).strftime("%d-%m-%Y")
    guardar_config(config)


def instalar_skills(v: dict) -> None:
    paso(7, "Comandos /recordar, /anotar, /entrevista y /terminado")
    for nombre in ("recordar", "anotar", "entrevista", "terminado"):
        plantilla = (MEM / "skills" / nombre / "SKILL.md").read_text(encoding="utf-8-sig")
        destino = CLAUDE / "skills" / nombre / "SKILL.md"
        resultado = escribir_si_cambia(destino, rellenar(plantilla, v))
        if resultado == "igual":
            ok(f"/{nombre} ya estaba al día")
        elif resultado == "creado":
            ok(f"/{nombre} instalado en {destino}")
        else:
            ok(f"/{nombre} actualizado (la versión anterior quedó en estado/respaldos/)")


def script_de(hook) -> str | None:
    comando = hook.get("command", "") if isinstance(hook, dict) else ""
    return next((s for s in SCRIPTS_DE_HOOKS if s in str(comando)), None)


def mezclar(actual: dict, nuevo: dict):
    """Agrega a settings lo de la memoria sin tocar lo demás. Devuelve (settings, cambios, avisos)."""
    cambios, avisos = [], []
    if "cleanupPeriodDays" in nuevo:
        if "cleanupPeriodDays" not in actual:
            actual["cleanupPeriodDays"] = nuevo["cleanupPeriodDays"]
            cambios.append(f"cleanupPeriodDays = {nuevo['cleanupPeriodDays']} (Claude Code ya "
                           "no borra las conversaciones antiguas después de 30 días)")
        elif actual["cleanupPeriodDays"] != nuevo["cleanupPeriodDays"]:
            avisos.append(f"cleanupPeriodDays ya era {actual['cleanupPeriodDays']}: se dejó así.")
    hooks = actual.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise ValueError("la parte 'hooks' no tiene el formato esperado")
    for evento, grupos in nuevo.get("hooks", {}).items():
        lista = hooks.setdefault(evento, [])
        if not isinstance(lista, list):
            raise ValueError(f"la parte 'hooks.{evento}' no tiene el formato esperado")
        for grupo in grupos:
            for hook in grupo.get("hooks", []):
                script = script_de(hook)
                existente = next((h for g in lista if isinstance(g, dict)
                                  for h in (g.get("hooks") or [])
                                  if script and script_de(h) == script), None)
                if existente is None:
                    otros = {k: x for k, x in grupo.items() if k != "hooks"}
                    lista.append({**otros, "hooks": [hook]})
                    cambios.append(f"hook {evento} agregado ({script})")
                elif existente != hook:
                    existente.clear()
                    existente.update(hook)
                    cambios.append(f"hook {evento} actualizado ({script})")
    return actual, cambios, avisos


def configurar_hooks(v: dict) -> None:
    paso(8, "Hooks en ~/.claude/settings.json (guardar y cargar la memoria)")
    plantilla = json.loads((MEM / "config" / "settings-memoria.json").read_text(encoding="utf-8-sig"))
    nuevo = recorrer(plantilla, lambda t: rellenar(t, v))
    actual = {}
    if SETTINGS.exists():
        texto = SETTINGS.read_text(encoding="utf-8-sig")
        try:
            actual = json.loads(texto) if texto.strip() else {}
        except json.JSONDecodeError as e:
            ojo(f"settings.json tiene un error de formato (línea {e.lineno}) y no lo toqué. "
                "Pídele a Claude que lo revise y vuelve a correr este script.")
            return
        if not isinstance(actual, dict):
            ojo("settings.json no tiene el formato esperado y no lo toqué.")
            return
    try:
        mezclado, cambios, avisos = mezclar(copy.deepcopy(actual), nuevo)
    except ValueError as e:
        ojo(f"No toqué settings.json: {e}. Pídele a Claude que lo revise.")
        return
    for a in avisos:
        ok(a)
    if not cambios:
        ok("Ya estaba todo configurado")
        return
    if SETTINGS.exists():
        respaldar(SETTINGS)
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(mezclado, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8", newline="\n")
    for c in cambios:
        ok(c)
    if actual:
        ok("Lo demás de settings.json quedó igual (copia anterior en estado/respaldos/)")


def separar_frontmatter(texto: str):
    """Devuelve (descripción, cuerpo) de un SKILL.md."""
    m = re.match(r"---\n(.*?)\n---\n", texto, re.S)
    if not m:
        return "", texto.strip()
    desc = re.search(r"^description:\s*(.+)$", m.group(1), re.M)
    return (desc.group(1).strip() if desc else ""), texto[m.end():].strip()


def preparar_tareas(v: dict) -> None:
    paso(9, "Tareas programadas")
    partes = [
        "Crea estas dos tareas programadas con tu herramienta de tareas programadas. Usa "
        "exactamente el identificador, el título, el horario, la descripción y las "
        "instrucciones de cada una, sin cambiar nada. Después muéstrame la lista de mis "
        "tareas programadas para confirmar que quedaron.\n"]
    for i, (tid, titulo, cron, cuando) in enumerate(TAREAS, 1):
        plantilla = (MEM / "tareas-programadas" / tid / "SKILL.md").read_text(encoding="utf-8-sig")
        descripcion, cuerpo = separar_frontmatter(plantilla)
        partes.append(
            f"=== Tarea {i} de {len(TAREAS)}\n"
            f"Identificador: {tid}\n"
            f"Título: {titulo}\n"
            f"Horario: {cuando} (cron: {cron})\n"
            f"Descripción: {descripcion}\n"
            "Instrucciones (todo lo que está entre <<< y >>>):\n"
            f"<<<\n{rellenar(cuerpo, v)}\n>>>\n")
    texto = "\n".join(partes)
    TEXTO_TAREAS.write_text(texto, encoding="utf-8", newline="\n")
    print("\n" + "-" * 78)
    print(texto)
    print("-" * 78)
    ok(f"Este texto también quedó en {TEXTO_TAREAS}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Instala la memoria de Claude Code para una persona.")
    ap.add_argument("--nombre", help='tu nombre, por ejemplo: --nombre "Ana María"')
    ap.add_argument("--importar", action=argparse.BooleanOptionalAction, default=None,
                    help="agregar (o con --no-importar, no agregar) las conversaciones "
                         "que ya hay en este computador")
    args = ap.parse_args()

    print("Memoria de Claude Code · instalación")
    print(f"Python: {sys.executable}")
    revisar_carpeta()
    config = leer_config()
    nombre = pedir_nombre(args, config)
    bajar_modelo(instalar_paquetes())
    crear_indice_y_resumen(nombre)
    importar(args, config)
    v = valores(config)
    instalar_skills(v)
    configurar_hooks(v)
    preparar_tareas(v)

    print("\n" + "=" * 78)
    if problemas:
        print("Terminó, pero quedaron cosas por revisar:")
        for p in problemas:
            print(f" - {p}")
    else:
        print(f"Listo, {nombre}. La memoria quedó instalada.")
    print(f"""
Próximos pasos:
 1. Cierra Claude (la app o la terminal) y ábrelo de nuevo. La memoria empieza a
    funcionar en las sesiones nuevas.
 2. Crea las dos tareas programadas: abre {TEXTO_TAREAS.name} (está en
    {MEM}), copia todo el texto y pégalo en una sesión nueva de Claude Code.
 3. Escribe /entrevista en Claude Code para armar tu rumbo (tu misión, metas y
    prioridades). Claude lo lee al empezar cada sesión.
 4. Conversa un poco con Claude y después revisa que todo esté bien con:
      python -I $HOME\\.claude\\memoria\\scripts\\estado.py
    Tiene que terminar en "TODO BIEN".""")


if __name__ == "__main__":
    main()
