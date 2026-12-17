"""Hook Stop: guarda en la memoria lo nuevo de la conversación.

Claude Code lo ejecuta al terminar cada respuesta y le pasa por stdin un JSON
con transcript_path. Lee solo lo que se agregó desde la última vez, saca los
mensajes de la persona (su nombre está en config.json) y los textos de Claude (sin herramientas ni avisos
internos), los agrega al archivo .md del día y los indexa.

También guarda en el índice el título que la app le dio a la conversación (tabla
sesiones), para que /recordar pueda mostrarlo.

Las tareas programadas (su primer mensaje empieza con <scheduled-task name="…">) se
guardan con el proyecto "tarea" y su mensaje inicial abreviado: búsquedas y repasos
las dejan fuera.

Nunca bloquea a Claude: cualquier fallo queda en errores.log y sale con 0.
"""
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import (ARCHIVO, ESTADO, LIMITE_TEXTO, MEM, NOMBRE,  # noqa: E402
                   PROYECTO_TAREA, ahora, conectar, escribir_marca, guardar_titulo,
                   leer_stdin, log_error, titulo_guardado)

# Bloques que Claude Code inyecta en los mensajes y que no son palabras de nadie.
RE_INYECTADO = re.compile(
    r"<(system-reminder|local-command-stdout|local-command-caveat)>.*?</\1>", re.S)
# Así empieza el primer mensaje de una tarea programada.
RE_TAREA = re.compile(r'^\s*<scheduled-task name="([^"]+)"')


def nombre_tarea(texto: str) -> str:
    """Nombre de la tarea programada si el mensaje es su instrucción inicial; si no, ''."""
    m = RE_TAREA.match(texto)
    return m.group(1) if m else ""


def texto_de(contenido) -> str:
    if isinstance(contenido, str):
        partes = [contenido]
    elif isinstance(contenido, list):
        partes = [b.get("text", "") for b in contenido
                  if isinstance(b, dict) and b.get("type") == "text"]
    else:
        return ""
    texto = "\n\n".join(p for p in partes if p)
    texto = RE_INYECTADO.sub("", texto).replace("\r\n", "\n").strip()
    return "" if texto == "(no content)" else texto


def nombre_proyecto(cwd: str) -> str:
    if not cwd:
        return "desconocido"
    if "scratch-workspaces" in cwd:
        return "sin-carpeta"
    nombre = re.sub(r"[^\w\-]+", "-", Path(cwd).name, flags=re.U).strip("-")
    return (nombre or "proyecto")[:40]


def hora_local(ts: str) -> dt.datetime:
    try:
        return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
    except Exception:
        return dt.datetime.now().astimezone()


def recortar(texto: str) -> str:
    if len(texto) <= LIMITE_TEXTO:
        return texto
    return texto[:LIMITE_TEXTO] + "\n\n[…recortado]"


def leer_nuevas_lineas(ruta: str, offset: int):
    """Devuelve las líneas completas agregadas desde offset y el nuevo offset."""
    with open(ruta, "rb") as f:
        f.seek(0, 2)
        tam = f.tell()
        if offset > tam:          # la conversación se reescribió: empezar de nuevo
            offset = 0
        f.seek(offset)
        data = f.read()
    corte = data.rfind(b"\n")
    if corte == -1:
        return [], offset         # la última línea aún se está escribiendo
    completo = data[:corte + 1]
    return completo.splitlines(), offset + len(completo)


def titulo_en_lineas(lineas) -> str:
    """Último título de la app ("type": "custom-title") que aparece en estas líneas."""
    titulo = ""
    for raw in lineas:
        if b'"custom-title"' not in raw:
            continue
        try:
            o = json.loads(raw)
        except Exception:
            continue
        if o.get("type") == "custom-title" and o.get("customTitle"):
            titulo = str(o["customTitle"]).strip()
    return titulo


def titulo_de_conversacion(ruta: str) -> str:
    """Título de una conversación completa (para importar el historial)."""
    titulo = titulo_guardado(ruta)
    if titulo:
        return titulo
    try:
        with open(ruta, "rb") as f:
            return titulo_en_lineas(f)
    except Exception:
        return ""


def extraer_entradas(lineas):
    entradas = []
    for raw in lineas:
        try:
            o = json.loads(raw)
        except Exception:
            continue
        tipo = o.get("type")
        if tipo not in ("user", "assistant"):
            continue
        if o.get("isSidechain") or o.get("isMeta"):
            continue                # subagentes e instrucciones internas
        texto = texto_de((o.get("message") or {}).get("content"))
        if not texto:
            continue                # llamadas y resultados de herramientas
        rol = "usuario" if tipo == "user" else "claude"
        if entradas and rol == "claude" and entradas[-1]["rol"] == "claude":
            entradas[-1]["texto"] += "\n\n" + texto   # un solo bloque por respuesta
            continue
        uid = o.get("uuid") or hashlib.sha1(raw).hexdigest()
        entradas.append({"rol": rol, "texto": texto, "ts": o.get("timestamp", ""),
                         "uid": uid, "cwd": o.get("cwd", ""),
                         "sesion": o.get("sessionId", "")})
    return entradas


def guardar(entradas, con) -> int:
    nuevos = 0
    for e in entradas:
        if con.execute("SELECT 1 FROM turnos WHERE uid=?", (e["uid"],)).fetchone():
            continue
        hl = hora_local(e["ts"])
        proyecto = e.get("proyecto") or nombre_proyecto(e["cwd"])
        sesion = (e["sesion"] or "sinid")[:8]
        carpeta = ARCHIVO / hl.strftime("%Y-%m")
        carpeta.mkdir(parents=True, exist_ok=True)
        archivo = carpeta / f"{hl:%Y-%m-%d}_{proyecto}_{sesion}.md"
        if not archivo.exists():
            fila = con.execute("SELECT titulo FROM sesiones WHERE sesion=?",
                               (e["sesion"],)).fetchone()
            titulo = f"Título: {fila[0]}\n" if fila and fila[0] else ""
            archivo.write_text(
                f"# {hl:%Y-%m-%d} · {proyecto} · sesión {sesion}\n\n"
                f"Carpeta: {e['cwd'] or '—'}\n{titulo}", encoding="utf-8", newline="\n")
        with open(archivo, "r", encoding="utf-8") as f:
            n = sum(1 for _ in f)
        quien = NOMBRE if e["rol"] == "usuario" else "Claude"
        bloque = (f"\n## {hl:%H:%M} · {quien} <!-- id:{e['uid']} -->\n\n"
                  f"{recortar(e['texto'])}\n")
        with open(archivo, "a", encoding="utf-8", newline="\n") as f:
            f.write(bloque)
        con.execute(
            "INSERT INTO turnos(uid, ts, sesion, proyecto, rol, archivo, linea, texto)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (e["uid"], hl.isoformat(timespec="seconds"), e["sesion"], proyecto,
             e["rol"], archivo.relative_to(MEM).as_posix(), n + 2, e["texto"]))
        nuevos += 1
    return nuevos


def main() -> None:
    datos = leer_stdin()
    ruta = datos.get("transcript_path")
    if not ruta or not Path(ruta).exists():
        return
    nuevos = procesar(ruta)
    if nuevos:
        escribir_marca("ultimo_guardado.txt", f"{ahora()} · {nuevos} entradas nuevas")


def procesar(ruta: str) -> int:
    """Guarda lo nuevo de una conversación (.jsonl). Devuelve cuántas entradas agregó."""
    marca = ESTADO / (hashlib.sha1(ruta.encode("utf-8")).hexdigest()[:16] + ".json")
    con = conectar()
    try:
        con.execute("BEGIN IMMEDIATE")      # una sola escritura a la vez
        previo = json.loads(marca.read_text(encoding="utf-8")) if marca.exists() else {}
        lineas, nuevo_offset = leer_nuevas_lineas(ruta, previo.get("offset", 0))
        entradas = extraer_entradas(lineas)
        sesion = next((e["sesion"] for e in entradas if e["sesion"]), "") or Path(ruta).stem
        guardar_titulo(con, sesion, titulo_guardado(ruta) or titulo_en_lineas(lineas))
        tarea = marcar_tarea(entradas, previo.get("tarea"))
        nuevos = guardar(entradas, con) if entradas else 0
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK") if con.in_transaction else None
        raise
    finally:
        con.close()
    ESTADO.mkdir(parents=True, exist_ok=True)
    datos = {"ruta": ruta, "offset": nuevo_offset, "actualizado": ahora()}
    if tarea is not None:
        datos["tarea"] = tarea
    marca.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    return nuevos


def marcar_tareas_guardadas(con) -> int:
    """Pasa al proyecto "tarea" las conversaciones de tareas programadas guardadas antes de
    que existiera esta marca. Se puede correr las veces que se quiera. Devuelve cuántas filas."""
    cur = con.execute(
        "UPDATE turnos SET proyecto = ? WHERE proyecto != ? AND sesion IN "
        "(SELECT sesion FROM turnos WHERE rol = 'usuario' AND texto LIKE '<scheduled-task name=%')",
        (PROYECTO_TAREA, PROYECTO_TAREA))
    return cur.rowcount


def marcar_tarea(entradas, tarea):
    """Decide si la conversación es de una tarea programada y marca sus entradas.

    tarea: lo que ya se sabía (None = todavía no se vio el primer mensaje, '' = no es
    tarea, 'nombre' = sí). Devuelve el valor actualizado.
    """
    if tarea is None:
        primera = next((e for e in entradas if e["rol"] == "usuario"), None)
        if primera is not None:
            tarea = nombre_tarea(primera["texto"])
    if tarea:
        for e in entradas:
            e["proyecto"] = PROYECTO_TAREA
            if e["rol"] == "usuario" and nombre_tarea(e["texto"]):
                e["texto"] = f"[Tarea programada: {tarea}]"
    return tarea


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log_error("guardar_turno")
    sys.exit(0)
