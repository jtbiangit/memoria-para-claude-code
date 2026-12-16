"""Hook Stop: guarda en la memoria lo nuevo de la conversación.

Claude Code lo ejecuta al terminar cada respuesta y le pasa por stdin un JSON
con transcript_path. Lee solo lo que se agregó desde la última vez, saca los
mensajes de la persona (su nombre está en config.json) y los textos de Claude (sin herramientas ni avisos
internos), los agrega al archivo .md del día y los indexa.

Nunca bloquea a Claude: cualquier fallo queda en errores.log y sale con 0.
"""
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import (ARCHIVO, ESTADO, LIMITE_TEXTO, MEM, NOMBRE, ahora,  # noqa: E402
                   conectar, escribir_marca, leer_stdin, log_error)

# Bloques que Claude Code inyecta en los mensajes y que no son palabras de nadie.
RE_INYECTADO = re.compile(
    r"<(system-reminder|local-command-stdout|local-command-caveat)>.*?</\1>", re.S)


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
        proyecto = nombre_proyecto(e["cwd"])
        sesion = (e["sesion"] or "sinid")[:8]
        carpeta = ARCHIVO / hl.strftime("%Y-%m")
        carpeta.mkdir(parents=True, exist_ok=True)
        archivo = carpeta / f"{hl:%Y-%m-%d}_{proyecto}_{sesion}.md"
        if not archivo.exists():
            archivo.write_text(
                f"# {hl:%Y-%m-%d} · {proyecto} · sesión {sesion}\n\n"
                f"Carpeta: {e['cwd'] or '—'}\n", encoding="utf-8", newline="\n")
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
        offset = 0
        if marca.exists():
            offset = json.loads(marca.read_text(encoding="utf-8")).get("offset", 0)
        lineas, nuevo_offset = leer_nuevas_lineas(ruta, offset)
        nuevos = guardar(extraer_entradas(lineas), con) if lineas else 0
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK") if con.in_transaction else None
        raise
    finally:
        con.close()
    ESTADO.mkdir(parents=True, exist_ok=True)
    marca.write_text(json.dumps({"ruta": ruta, "offset": nuevo_offset,
                                 "actualizado": ahora()}), encoding="utf-8")
    return nuevos


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log_error("guardar_turno")
    sys.exit(0)
