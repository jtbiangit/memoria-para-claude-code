"""Piezas compartidas del sistema de memoria de Claude Code.

Todo vive en ~/.claude/memoria. Cada cosa tiene un solo lugar:
  archivo/AAAA-MM/*.md  conversaciones guardadas (fuente de verdad, legible)
  memoria.db            índice de búsqueda (se puede reconstruir desde archivo/)
  resumen.md            lo general: reglas para todo el trabajo, recordatorios y pendientes
                        (máx. 2.000 caracteres, se carga en cada sesión)
  rumbo.md              misión, metas y prioridades (máx. 1.500, se carga en cada sesión)
  decisiones.md         registro permanente de decisiones (solo se agregan líneas)
  entidades/            wiki: una página por proyecto, persona o tema, más indice.md
                        (el índice se carga en cada sesión; las páginas, cuando hacen falta)
  revisiones/           informes de la revisión semanal (los deja el sueño semanal)
  config.json           datos de la persona (su nombre); lo crea instalar.py
  estado/               marcas internas (hasta dónde se leyó cada conversación)
  errores.log           fallos de los scripts (los hooks nunca bloquean a Claude)
"""
import datetime as dt
import json
import os
import sqlite3
import sys
import traceback
from pathlib import Path

MEM = Path(os.environ.get("MEMORIA_DIR") or (Path.home() / ".claude" / "memoria"))
ARCHIVO = MEM / "archivo"
ESTADO = MEM / "estado"
DB = MEM / "memoria.db"
RESUMEN = MEM / "resumen.md"
RUMBO = MEM / "rumbo.md"            # misión, metas y prioridades (lo arma /entrevista)
DECISIONES = MEM / "decisiones.md"  # registro permanente de decisiones: solo se agregan líneas
LOG = MEM / "errores.log"
CONFIG = MEM / "config.json"
ENTIDADES = MEM / "entidades"       # wiki: una página por proyecto, persona o tema
INDICE = ENTIDADES / "indice.md"    # índice de la wiki: se carga en cada sesión
PLANTILLA_PAGINA = ENTIDADES / "_plantilla.md"  # forma de una página nueva
REVISIONES = MEM / "revisiones"     # informes de la revisión semanal


def leer_config() -> dict:
    """Lee config.json. Si falta o está mal escrito, devuelve {} (nunca se cae)."""
    try:
        datos = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
        return datos if isinstance(datos, dict) else {}
    except Exception:
        return {}


# Nombre de la persona dueña de esta memoria (se usa en los textos y en el archivo).
NOMBRE = str(leer_config().get("nombre") or "").strip() or "Usuario"

MODELOS = Path(os.environ.get("MEMORIA_MODELOS") or (MEM / "modelos"))
MODELO = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

LIMITE_RESUMEN = 2000   # caracteres del resumen que se cargan al iniciar sesión
LIMITE_RUMBO = 1500     # caracteres del rumbo que se cargan al iniciar sesión
LIMITE_INDICE = 1500    # caracteres del índice de la wiki que se cargan al iniciar sesión
LIMITE_TEXTO = 6000     # caracteres máximos por mensaje guardado en el archivo

# Las conversaciones de las tareas programadas se guardan con este proyecto. Búsquedas y
# repasos las dejan fuera, para que no se mezclen con el trabajo de la persona.
PROYECTO_TAREA = "tarea"

# Una sola lista de lo que instala y revisa la memoria (la usan instalar, estado y publicar).
COMANDOS = ("recordar", "anotar", "entrevista", "terminado")
SCRIPTS_DE_HOOKS = ("guardar_turno.py", "cargar_resumen.py")
TAREAS = [  # (identificador, título, cron, cuándo)
    ("memoria-sueno-semanal", "Memoria: sueño semanal", "0 16 * * 5",
     "todos los viernes a las 16:00"),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS turnos(
  id       INTEGER PRIMARY KEY,
  uid      TEXT UNIQUE NOT NULL,
  ts       TEXT NOT NULL,
  sesion   TEXT,
  proyecto TEXT,
  rol      TEXT,
  archivo  TEXT,
  linea    INTEGER,
  texto    TEXT NOT NULL
);
CREATE VIRTUAL TABLE IF NOT EXISTS turnos_fts USING fts5(
  texto, content='turnos', content_rowid='id',
  tokenize='unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS turnos_ai AFTER INSERT ON turnos BEGIN
  INSERT INTO turnos_fts(rowid, texto) VALUES (new.id, new.texto);
END;
CREATE TABLE IF NOT EXISTS fragmentos(
  id       INTEGER PRIMARY KEY,
  turno_id INTEGER NOT NULL,
  idx      INTEGER NOT NULL,
  texto    TEXT NOT NULL,
  vector   BLOB NOT NULL,
  UNIQUE(turno_id, idx)
);
CREATE TABLE IF NOT EXISTS sesiones(
  sesion      TEXT PRIMARY KEY,
  titulo      TEXT,
  actualizado TEXT
);
DROP TRIGGER IF EXISTS turnos_ad;
CREATE TRIGGER IF NOT EXISTS turnos_borrar AFTER DELETE ON turnos BEGIN
  INSERT INTO turnos_fts(turnos_fts, rowid, texto) VALUES ('delete', old.id, old.texto);
  DELETE FROM fragmentos WHERE turno_id = old.id;
END;
"""


def ahora() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log_error(contexto: str) -> None:
    """Anota el error en errores.log sin dejar que nada se caiga."""
    try:
        MEM.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"[{ahora()}] {contexto}\n{traceback.format_exc()}\n")
    except Exception:
        pass


def leer_stdin() -> dict:
    try:
        data = sys.stdin.buffer.read()
    except Exception:
        return {}
    if not data.strip():
        return {}
    return json.loads(data.decode("utf-8-sig"))


def conectar() -> sqlite3.Connection:
    MEM.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB, timeout=20, isolation_level=None)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    return con


def titulo_guardado(ruta) -> str:
    """Título que la app le dio a la conversación, si lo guardó junto al .jsonl.

    La app de escritorio deja <id>/custom-title.json al lado de <id>.jsonl, con
    {"customTitle": "..."}. Si no está o no se puede leer, devuelve ''.
    """
    try:
        p = Path(ruta)
        datos = json.loads((p.parent / p.stem / "custom-title.json")
                           .read_text(encoding="utf-8-sig"))
        return str(datos.get("customTitle") or "").strip()
    except Exception:
        return ""


def guardar_titulo(con, sesion: str, titulo: str) -> None:
    """Anota (o pone al día) el título de una sesión en el índice."""
    if not sesion or not titulo:
        return
    con.execute(
        "INSERT INTO sesiones(sesion, titulo, actualizado) VALUES (?,?,?) "
        "ON CONFLICT(sesion) DO UPDATE SET titulo=excluded.titulo, "
        "actualizado=excluded.actualizado WHERE sesiones.titulo IS NOT excluded.titulo",
        (sesion, titulo, ahora()))


def escribir_marca(nombre: str, texto: str) -> None:
    ESTADO.mkdir(parents=True, exist_ok=True)
    (ESTADO / nombre).write_text(texto, encoding="utf-8")


def leer_marca(nombre: str) -> str:
    p = ESTADO / nombre
    return p.read_text(encoding="utf-8").strip() if p.exists() else ""


def contar():
    """Largo de lo que se carga al abrir cada sesión: [(archivo, caracteres, límite)]."""
    salida = []
    for archivo, limite in ((RESUMEN, LIMITE_RESUMEN), (RUMBO, LIMITE_RUMBO),
                            (INDICE, LIMITE_INDICE)):
        largo = len(archivo.read_text(encoding="utf-8").strip()) if archivo.exists() else 0
        salida.append((archivo, largo, limite))
    return salida
