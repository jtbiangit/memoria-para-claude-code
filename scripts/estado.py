"""Revisa que la memoria esté funcionando.

Uso:  python -I $HOME/.claude/memoria/scripts/estado.py
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import (ARCHIVO, CONFIG, DB, DECISIONES, ENTIDADES, INDICE,  # noqa: E402
                   LIMITE_INDICE, LIMITE_RESUMEN, LIMITE_RUMBO, LOG, MEM, NOMBRE,
                   RESUMEN, REVISIONES, RUMBO, conectar, leer_config, leer_marca)

SETTINGS = Path.home() / ".claude" / "settings.json"
SKILLS = Path.home() / ".claude" / "skills"


def tam(bytes_: int) -> str:
    for unidad in ("B", "KB", "MB", "GB"):
        if bytes_ < 1024:
            return f"{bytes_:.0f} {unidad}"
        bytes_ /= 1024
    return f"{bytes_:.1f} TB"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    alertas = []
    print(f"Memoria de Claude Code · {MEM}\n")

    # Dueño de la memoria
    if leer_config().get("nombre"):
        print(f"Nombre (config.json):          {NOMBRE}")
    else:
        print(f"Nombre (config.json):          NO ({CONFIG.name} falta o no tiene nombre)")
        alertas.append("Falta config.json con el nombre: correr scripts/instalar.py.")

    # Hooks configurados
    try:
        hooks = json.loads(SETTINGS.read_text(encoding="utf-8-sig")).get("hooks", {})
        texto_hooks = json.dumps(hooks)
        ok_guardar = "guardar_turno.py" in texto_hooks
        ok_cargar = "cargar_resumen.py" in texto_hooks
    except Exception:
        ok_guardar = ok_cargar = False
    print(f"Hook guardar (Stop):           {'sí' if ok_guardar else 'NO'}")
    print(f"Hook cargar (SessionStart):    {'sí' if ok_cargar else 'NO'}")
    if not (ok_guardar and ok_cargar):
        alertas.append("Falta un hook en ~/.claude/settings.json.")

    # Comandos
    faltan = []
    for nombre in ("recordar", "anotar", "entrevista", "terminado"):
        skill = SKILLS / nombre / "SKILL.md"
        if not skill.exists() or "{{" in skill.read_text(encoding="utf-8"):
            faltan.append("/" + nombre)
    print(f"Comandos (4):                  {'NO: ' + ', '.join(faltan) if faltan else 'sí'}")
    if faltan:
        alertas.append(f"Faltan o están incompletos {', '.join(faltan)} en ~/.claude/skills: "
                       "correr scripts/instalar.py.")

    # Turnos guardados
    con = conectar()
    total = con.execute("SELECT COUNT(*) FROM turnos").fetchone()[0]
    por_rol = dict(con.execute("SELECT rol, COUNT(*) FROM turnos GROUP BY rol").fetchall())
    sesiones = con.execute("SELECT COUNT(DISTINCT sesion) FROM turnos").fetchone()[0]
    ultimo = con.execute(
        "SELECT ts, proyecto, archivo FROM turnos ORDER BY ts DESC LIMIT 1").fetchone()
    con.close()
    print(f"\nEntradas guardadas:            {total} "
          f"({NOMBRE} {por_rol.get('usuario', 0)}, Claude {por_rol.get('claude', 0)})")
    print(f"Sesiones distintas:            {sesiones}")
    if ultimo:
        print(f"Último mensaje guardado:       {ultimo[0]} · {ultimo[1]}")
        print(f"                               {ultimo[2]}")
        dias = (dt.datetime.now().astimezone()
                - dt.datetime.fromisoformat(ultimo[0])).days
        if dias >= 3:
            alertas.append(f"No se guarda nada hace {dias} días: revisar el hook Stop.")
    else:
        alertas.append("Todavía no hay nada guardado.")
    print(f"Última corrida del guardado:   {leer_marca('ultimo_guardado.txt') or '—'}")

    # Archivo y tamaño
    mds = list(ARCHIVO.rglob("*.md")) if ARCHIVO.exists() else []
    peso_md = sum(p.stat().st_size for p in mds)
    peso_db = sum(p.stat().st_size for p in MEM.glob("memoria.db*"))
    print(f"\nArchivos de conversación:      {len(mds)} ({tam(peso_md)})")
    print(f"Índice de búsqueda:            {tam(peso_db)}")

    # Búsqueda por significado
    con = conectar()
    trozos = con.execute("SELECT COUNT(*) FROM fragmentos").fetchone()[0]
    sin_vector = con.execute(
        "SELECT COUNT(*) FROM turnos t WHERE NOT EXISTS "
        "(SELECT 1 FROM fragmentos f WHERE f.turno_id = t.id)").fetchone()[0]
    con.close()
    try:
        import significado
        instalada = significado.disponible()
    except Exception:
        instalada = False
    print(f"Búsqueda por significado:      {'instalada' if instalada else 'NO instalada'}"
          f" · {trozos} trozos · {sin_vector} mensajes por procesar")
    if not instalada:
        alertas.append("La búsqueda por significado no está instalada o falta el modelo.")
    elif sin_vector > 500:
        alertas.append(f"Hay {sin_vector} mensajes sin procesar por significado: "
                       "se procesan solos en la próxima búsqueda, pero puede tardar.")

    # Resumen
    if RESUMEN.exists():
        largo = len(RESUMEN.read_text(encoding="utf-8").strip())
        print(f"\nResumen:                       {largo} / {LIMITE_RESUMEN} caracteres")
        if largo > LIMITE_RESUMEN:
            alertas.append("El resumen pasa de 2.000 caracteres: se está cortando.")
    else:
        print("\nResumen:                       no existe")
        alertas.append("No existe resumen.md.")
    print(f"Última carga del resumen:      {leer_marca('ultima_carga.txt') or '—'}")

    # Rumbo (no es obligatorio: solo avisa)
    if RUMBO.exists():
        texto_rumbo = RUMBO.read_text(encoding="utf-8").strip()
        m = re.search(r"Actualizado:\s*(\d{4}-\d{2}-\d{2})", texto_rumbo)
        edad = ""
        if m:
            dias_rumbo = (dt.date.today() - dt.date.fromisoformat(m.group(1))).days
            edad = f" · actualizado hace {dias_rumbo} días"
            if dias_rumbo > 90:
                edad += " (conviene repasarlo con /entrevista)"
        print(f"Rumbo:                         {len(texto_rumbo)} / {LIMITE_RUMBO} caracteres{edad}")
        if len(texto_rumbo) > LIMITE_RUMBO:
            alertas.append("El rumbo pasa de 1.500 caracteres: se está cortando.")
    else:
        print("Rumbo:                         todavía no existe (se arma con /entrevista)")

    # Registro de decisiones
    if DECISIONES.exists():
        lineas_dec = [l for l in DECISIONES.read_text(encoding="utf-8").splitlines()
                      if l.startswith("- ")]
        ultima = lineas_dec[-1][2:12] if lineas_dec else "—"
        print(f"Decisiones registradas:        {len(lineas_dec)} · la última del {ultima}")
    else:
        print("Decisiones registradas:        NO existe decisiones.md")
        alertas.append("No existe decisiones.md: correr scripts/instalar.py.")

    # Wiki por proyecto (entidades/)
    if INDICE.exists():
        texto_indice = INDICE.read_text(encoding="utf-8")
        largo_indice = len(texto_indice.strip())
        paginas = sorted(p for p in ENTIDADES.glob("*.md")
                         if p.name != INDICE.name and not p.name.startswith("_"))
        # Solo cuentan las líneas de la lista ("- [Nombre](pagina.md) · …"), no el ejemplo del título.
        enlaces = set(re.findall(r"^\s*- \[[^\]]*\]\(([^)\s#]+\.md)\)", texto_indice, re.M))
        print(f"\nWiki:                          {len(paginas)} páginas · índice "
              f"{largo_indice} / {LIMITE_INDICE} caracteres")
        if largo_indice > LIMITE_INDICE:
            alertas.append("Wiki: el índice pasa de 1.500 caracteres: se está cortando.")
        rotos = sorted(e for e in enlaces if not (ENTIDADES / e).exists())
        if rotos:
            alertas.append(f"Wiki: el índice apunta a páginas que no existen: {', '.join(rotos)}.")
        sin_indice = [p.name for p in paginas if p.name not in enlaces]
        if sin_indice:
            alertas.append(f"Wiki: páginas sin línea en el índice: {', '.join(sin_indice)}.")
        sin_partes = [p.name for p in paginas
                      if not all(s in p.read_text(encoding="utf-8")
                                 for s in ("## Estado actual", "## Registro"))]
        if sin_partes:
            alertas.append("Wiki: páginas sin «## Estado actual» o «## Registro»: "
                           f"{', '.join(sin_partes)}.")
    else:
        print("\nWiki:                          NO existe entidades/indice.md")
        alertas.append("No existe la wiki (entidades/indice.md): correr scripts/instalar.py.")

    # Revisión semanal (la deja el sueño semanal en revisiones/)
    revisiones = sorted(REVISIONES.glob("revision_*.md")) if REVISIONES.exists() else []
    if revisiones:
        ultima_rev = revisiones[-1].stem.replace("revision_", "")
        print(f"Última revisión semanal:       {ultima_rev} · {revisiones[-1]}")
        try:
            dias_rev = (dt.date.today() - dt.date.fromisoformat(ultima_rev)).days
            if dias_rev > 14:
                alertas.append(f"La última revisión semanal es de hace {dias_rev} días: "
                               "revisar la tarea «Memoria: sueño semanal».")
        except ValueError:
            pass
    else:
        print("Última revisión semanal:       todavía ninguna (la deja el sueño semanal)")

    # Errores
    if LOG.exists() and LOG.stat().st_size:
        lineas = LOG.read_text(encoding="utf-8").splitlines()
        cabeceras = [l for l in lineas if l.startswith("[")]
        print(f"\nErrores registrados:           {len(cabeceras)}")
        for l in cabeceras[-3:]:
            print(f"   {l}")
        alertas.append(f"Hay errores en {LOG.name}: revisar el detalle.")
    else:
        print("\nErrores registrados:           0")

    print("\n" + ("TODO BIEN" if not alertas else "REVISAR:"))
    for a in alertas:
        print(f" - {a}")


if __name__ == "__main__":
    main()
