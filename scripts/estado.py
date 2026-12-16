"""Revisa que la memoria esté funcionando.

Uso:  python -I $HOME/.claude/memoria/scripts/estado.py            informe completo
      python -I $HOME/.claude/memoria/scripts/estado.py --contar   largo del resumen, el rumbo
                                                                   y el índice de la wiki

alertas_rapidas() es la revisión corta que corre cargar_resumen.py al abrir cada
sesión: si algo falla, Claude lo avisa en una línea.
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import (ARCHIVO, COMANDOS, CONFIG, DECISIONES, ENTIDADES, INDICE,  # noqa: E402
                   LOG, MEM, NOMBRE, RESUMEN, REVISIONES, RUMBO, ESTADO, conectar, contar,
                   leer_config, leer_marca)

SETTINGS = Path.home() / ".claude" / "settings.json"
SKILLS = Path.home() / ".claude" / "skills"
DIAS_SUENO = 10      # más que esto sin sueño semanal = algo falla
DIAS_ERRORES = 7     # errores de los últimos N días cuentan como recientes


def tam(bytes_: int) -> str:
    for unidad in ("B", "KB", "MB", "GB"):
        if bytes_ < 1024:
            return f"{bytes_:.0f} {unidad}"
        bytes_ /= 1024
    return f"{bytes_:.1f} TB"


def fecha_de(texto: str):
    """Primera fecha AAAA-MM-DD de un texto, o None."""
    m = re.search(r"\d{4}-\d{2}-\d{2}", texto or "")
    try:
        return dt.date.fromisoformat(m.group(0)) if m else None
    except ValueError:
        return None


# ------------------------------------------------------------ revisiones sueltas

def hooks_ok():
    """(guardar, cargar): si cada hook está en ~/.claude/settings.json."""
    try:
        texto = json.dumps(json.loads(SETTINGS.read_text(encoding="utf-8-sig")).get("hooks", {}))
    except Exception:
        return False, False
    return "guardar_turno.py" in texto, "cargar_resumen.py" in texto


def errores(dias=None):
    """Cabeceras de errores.log ("[fecha hora] dónde"); con dias, solo las recientes."""
    if not LOG.exists() or not LOG.stat().st_size:
        return []
    cabeceras = [l for l in LOG.read_text(encoding="utf-8").splitlines() if l.startswith("[")]
    if dias is None:
        return cabeceras
    limite = dt.date.today() - dt.timedelta(days=dias)
    return [l for l in cabeceras if (fecha_de(l) or limite) > limite]


def ultimo_sueno():
    """Fecha de la última corrida del sueño semanal (revisiones/ o estado/suenos.log)."""
    fechas = [fecha_de(p.stem) for p in REVISIONES.glob("revision_*.md")] if REVISIONES.exists() else []
    log = ESTADO / "suenos.log"
    if log.exists():
        lineas = [l for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
        if lineas:
            fechas.append(fecha_de(lineas[-1]))
    fechas = [f for f in fechas if f]
    return max(fechas) if fechas else None


def instalada_el():
    """Fecha aproximada de instalación: la primera línea de decisiones.md."""
    if not DECISIONES.exists():
        return None
    fechas = [fecha_de(l) for l in DECISIONES.read_text(encoding="utf-8").splitlines()
              if l.startswith("- ")]
    fechas = [f for f in fechas if f]
    return min(fechas) if fechas else None


def alertas_rapidas(carga_anterior: str = "") -> list:
    """Revisión corta (sin cargar el modelo) para el aviso al abrir cada sesión.

    carga_anterior: la marca de la sesión anterior (estado/ultima_carga.txt), leída antes
    de que la sesión nueva la reemplace.
    """
    alertas = []
    guardar, _ = hooks_ok()
    if not guardar:
        alertas.append("falta el hook que guarda las conversaciones en ~/.claude/settings.json")
    recientes = errores(DIAS_ERRORES)
    if recientes:
        alertas.append(f"hay {len(recientes)} error(es) de los últimos {DIAS_ERRORES} días "
                       f"en {LOG.name}")
    guardado = fecha_de(leer_marca("ultimo_guardado.txt"))
    anterior = fecha_de(carga_anterior)
    hoy = dt.date.today()
    if guardado and anterior and (anterior - guardado).days >= 1 and (hoy - guardado).days >= 3:
        alertas.append(f"hubo sesiones después del {guardado} pero no se guardó nada desde ese día")
    sueno = ultimo_sueno()
    if sueno and (hoy - sueno).days > DIAS_SUENO:
        alertas.append(f"el sueño semanal no corre desde el {sueno}")
    elif not sueno and (instalada_el() or hoy) < hoy - dt.timedelta(days=DIAS_SUENO):
        alertas.append("el sueño semanal no ha corrido nunca")
    return alertas


# ------------------------------------------------------------ informe completo

def imprimir_contar() -> None:
    for archivo, largo, limite in contar():
        estado = "OK" if largo <= limite else f"PASADO por {largo - limite}"
        print(f"{archivo.parent.name + '/' if archivo.parent != MEM else ''}{archivo.name}: "
              f"{largo} / {limite} caracteres · {estado}")


def informe() -> None:
    alertas = []
    print(f"Memoria de Claude Code · {MEM}\n")

    if leer_config().get("nombre"):
        print(f"Nombre (config.json):          {NOMBRE}")
    else:
        print(f"Nombre (config.json):          NO ({CONFIG.name} falta o no tiene nombre)")
        alertas.append("Falta config.json con el nombre: correr scripts/instalar.py.")

    guardar, cargar = hooks_ok()
    print(f"Hook guardar (Stop):           {'sí' if guardar else 'NO'}")
    print(f"Hook cargar (SessionStart):    {'sí' if cargar else 'NO'}")
    if not (guardar and cargar):
        alertas.append("Falta un hook en ~/.claude/settings.json.")

    faltan = [f"/{n}" for n in COMANDOS
              if not (SKILLS / n / "SKILL.md").exists()
              or "{{" in (SKILLS / n / "SKILL.md").read_text(encoding="utf-8")]
    print(f"Comandos ({len(COMANDOS)}):                  "
          f"{'NO: ' + ', '.join(faltan) if faltan else 'sí'}")
    if faltan:
        alertas.append(f"Faltan o están incompletos {', '.join(faltan)} en ~/.claude/skills: "
                       "correr scripts/instalar.py.")

    con = conectar()
    total = con.execute("SELECT COUNT(*) FROM turnos").fetchone()[0]
    por_rol = dict(con.execute("SELECT rol, COUNT(*) FROM turnos GROUP BY rol").fetchall())
    sesiones = con.execute("SELECT COUNT(DISTINCT sesion) FROM turnos").fetchone()[0]
    tareas = con.execute("SELECT COUNT(DISTINCT sesion) FROM turnos WHERE proyecto = 'tarea'"
                         ).fetchone()[0]
    ultimo = con.execute(
        "SELECT ts, proyecto, archivo FROM turnos ORDER BY ts DESC LIMIT 1").fetchone()
    trozos = con.execute("SELECT COUNT(*) FROM fragmentos").fetchone()[0]
    sin_vector = con.execute(
        "SELECT COUNT(*) FROM turnos t WHERE NOT EXISTS "
        "(SELECT 1 FROM fragmentos f WHERE f.turno_id = t.id)").fetchone()[0]
    con.close()
    print(f"\nEntradas guardadas:            {total} "
          f"({NOMBRE} {por_rol.get('usuario', 0)}, Claude {por_rol.get('claude', 0)})")
    print(f"Sesiones distintas:            {sesiones}"
          + (f" ({tareas} de tareas programadas, apartadas)" if tareas else ""))
    if ultimo:
        print(f"Último mensaje guardado:       {ultimo[0]} · {ultimo[1]}")
        print(f"                               {ultimo[2]}")
        dias = (dt.datetime.now().astimezone() - dt.datetime.fromisoformat(ultimo[0])).days
        if dias >= 3:
            alertas.append(f"No se guarda nada hace {dias} días: revisar el hook Stop.")
    else:
        alertas.append("Todavía no hay nada guardado.")
    print(f"Última corrida del guardado:   {leer_marca('ultimo_guardado.txt') or '—'}")

    mds = list(ARCHIVO.rglob("*.md")) if ARCHIVO.exists() else []
    print(f"\nArchivos de conversación:      {len(mds)} ({tam(sum(p.stat().st_size for p in mds))})")
    print(f"Índice de búsqueda:            {tam(sum(p.stat().st_size for p in MEM.glob('memoria.db*')))}")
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

    print()
    nombres = {RESUMEN: "Resumen", RUMBO: "Rumbo", INDICE: "Índice de la wiki"}
    for archivo, largo, limite in contar():
        nombre = nombres[archivo]
        if not archivo.exists():
            print(f"{nombre + ':':<31}no existe")
            if archivo != RUMBO:   # el rumbo es optativo: lo arma /entrevista
                alertas.append(f"No existe {archivo.name}: correr scripts/instalar.py.")
            continue
        extra = ""
        if archivo == RUMBO:
            m = re.search(r"Actualizado:\s*(\d{4}-\d{2}-\d{2})", archivo.read_text(encoding="utf-8"))
            actualizado = fecha_de(m.group(1)) if m else None
            if actualizado:
                dias_rumbo = (dt.date.today() - actualizado).days
                extra = f" · actualizado hace {dias_rumbo} días"
                if dias_rumbo > 90:
                    extra += " (conviene repasarlo con /entrevista)"
        print(f"{nombre + ':':<31}{largo} / {limite} caracteres{extra}")
        if largo > limite:
            alertas.append(f"{archivo.name} pasa de {limite} caracteres: se está cortando.")
    print(f"Última carga al abrir sesión:  {leer_marca('ultima_carga.txt') or '—'}")

    if DECISIONES.exists():
        lineas_dec = [l for l in DECISIONES.read_text(encoding="utf-8").splitlines()
                      if l.startswith("- ")]
        print(f"Decisiones registradas:        {len(lineas_dec)} · la última del "
              f"{lineas_dec[-1][2:12] if lineas_dec else '—'}")
    else:
        print("Decisiones registradas:        NO existe decisiones.md")
        alertas.append("No existe decisiones.md: correr scripts/instalar.py.")

    if INDICE.exists():
        texto_indice = INDICE.read_text(encoding="utf-8")
        paginas = sorted(p for p in ENTIDADES.glob("*.md")
                         if p.name != INDICE.name and not p.name.startswith("_"))
        # Solo cuentan las líneas de la lista ("- [Nombre](pagina.md) · …").
        enlaces = set(re.findall(r"^\s*- \[[^\]]*\]\(([^)\s#]+\.md)\)", texto_indice, re.M))
        print(f"Wiki:                          {len(paginas)} páginas")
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

    sueno = ultimo_sueno()
    print(f"Último sueño semanal:          {sueno or 'todavía ninguno'}")

    todos = errores()
    print(f"\nErrores registrados:           {len(todos)}"
          + (f" ({len(errores(DIAS_ERRORES))} de los últimos {DIAS_ERRORES} días)" if todos else ""))
    for l in todos[-3:]:
        print(f"   {l}")

    # Las revisiones del aviso al abrir (errores recientes, sueño), con mayúscula y punto.
    alertas += [a[0].upper() + a[1:] + "." for a in alertas_rapidas(leer_marca("ultima_carga.txt"))
                if not a.startswith("falta el hook")]

    print("\n" + ("TODO BIEN" if not alertas else "REVISAR:"))
    for a in alertas:
        print(f" - {a}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Revisa que la memoria esté funcionando.")
    ap.add_argument("--contar", action="store_true",
                    help="solo el largo del resumen, el rumbo y el índice de la wiki")
    if ap.parse_args().contar:
        imprimir_contar()
    else:
        informe()


if __name__ == "__main__":
    main()
