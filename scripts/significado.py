"""Búsqueda por significado: convierte textos en vectores con un modelo local.

El modelo (paraphrase-multilingual-MiniLM-L12-v2, ~240 MB) vive en
~/.claude/memoria/modelos y se usa sin conexión: nada sale del computador.
Lee hasta ~128 palabras por vez, así que los mensajes largos se cortan en
trozos de ~450 caracteres que se solapan un poco.
"""
import os
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import MODELO, MODELOS, PROYECTO_TAREA  # noqa: E402

TAM_TROZO = 450
SOLAPE = 80
_modelo = None


def disponible() -> bool:
    try:
        import fastembed  # noqa: F401
    except Exception:
        return False
    return MODELOS.exists() and any(MODELOS.iterdir())


def modelo():
    global _modelo
    if _modelo is None:
        os.environ["HF_HUB_OFFLINE"] = "1"          # nunca sale a internet
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
        warnings.filterwarnings("ignore")
        try:
            from loguru import logger
            logger.remove()
        except Exception:
            pass
        from fastembed import TextEmbedding
        _modelo = TextEmbedding(MODELO, cache_dir=str(MODELOS))
    return _modelo


def trozos(texto: str):
    texto = " ".join(texto.split())
    if len(texto) <= TAM_TROZO:
        return [texto]
    salida, inicio = [], 0
    while inicio < len(texto):
        fin = min(len(texto), inicio + TAM_TROZO)
        if fin < len(texto):
            espacio = texto.rfind(" ", inicio + TAM_TROZO // 2, fin)
            fin = espacio if espacio != -1 else fin
        salida.append(texto[inicio:fin].strip())
        if fin >= len(texto):
            break
        inicio = max(fin - SOLAPE, inicio + 1)
        espacio = texto.find(" ", inicio)
        inicio = espacio + 1 if espacio != -1 and espacio < fin else inicio
    return [s for s in salida if s]


def vectores(textos):
    import numpy as np
    vs = np.array(list(modelo().embed(textos, batch_size=32)), dtype=np.float32)
    normas = np.linalg.norm(vs, axis=1, keepdims=True)
    return vs / np.where(normas == 0, 1, normas)


def indexar_pendientes(con, avisar=None) -> int:
    """Calcula los vectores de los mensajes que todavía no tienen. Devuelve cuántos trozos."""
    pendientes = con.execute(
        "SELECT t.id, t.texto FROM turnos t "
        "WHERE NOT EXISTS (SELECT 1 FROM fragmentos f WHERE f.turno_id = t.id)").fetchall()
    if not pendientes:
        return 0
    filas = [(tid, i, trozo) for tid, texto in pendientes
             for i, trozo in enumerate(trozos(texto))]
    total = 0
    for inicio in range(0, len(filas), 256):
        lote = filas[inicio:inicio + 256]
        vs = vectores([f[2] for f in lote])
        con.execute("BEGIN IMMEDIATE")
        con.executemany(
            "INSERT OR IGNORE INTO fragmentos(turno_id, idx, texto, vector) VALUES (?,?,?,?)",
            [(tid, i, t, v.tobytes()) for (tid, i, t), v in zip(lote, vs)])
        con.execute("COMMIT")
        total += len(lote)
        if avisar:
            avisar(total, len(filas))
    return total


def buscar(con, pregunta, limite, desde=None, hasta=None, minimo=0.30, con_tareas=False):
    """Devuelve filas (id, ts, proyecto, rol, archivo, linea, trozo, similitud), mejor primero."""
    import numpy as np
    sql = ("SELECT f.turno_id, f.texto, f.vector, t.ts, t.proyecto, t.rol, t.archivo, t.linea "
           "FROM fragmentos f JOIN turnos t ON t.id = f.turno_id WHERE 1=1")
    args = []
    if not con_tareas:
        sql += " AND t.proyecto != ?"
        args.append(PROYECTO_TAREA)
    if desde:
        sql += " AND t.ts >= ?"
        args.append(desde)
    if hasta:
        sql += " AND t.ts < ?"
        args.append(hasta + "T99")
    filas = con.execute(sql, args).fetchall()
    if not filas:
        return []
    matriz = np.frombuffer(b"".join(f[2] for f in filas), dtype=np.float32).reshape(len(filas), -1)
    sims = matriz @ vectores([pregunta])[0]
    mejor = {}
    for fila, s in zip(filas, sims):
        tid = fila[0]
        if s >= minimo and (tid not in mejor or s > mejor[tid][1]):
            mejor[tid] = (fila, float(s))
    orden = sorted(mejor.values(), key=lambda x: x[1], reverse=True)[:limite]
    return [(f[0], f[3], f[4], f[5], f[6], f[7], f[1], s) for f, s in orden]
