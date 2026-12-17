"""Busca en la memoria y muestra los mejores fragmentos con fecha, archivo y línea.

Uso:
  python -I $HOME/.claude/memoria/scripts/buscar.py "¿qué decidimos sobre precios?"
  python -I .../buscar.py "precios" --n 12 --desde 2026-06-01 --hasta 2026-06-30

Primero muestra las líneas de decisiones.md (registro permanente de decisiones)
que comparten palabras con la pregunta. Después busca en las conversaciones
combinando palabra clave (aproxima plurales y conjugaciones recortando las
palabras) y significado (modelo local, ver significado.py).

Los resultados se agrupan por sesión: una sesión que cambió de carpeta queda
guardada en varios archivos, pero sale una sola vez, con su título en la app,
todas las carpetas por las que pasó, los documentos que creó (enlaces de Google
Docs/Drive, artifacts de claude.ai y archivos .md, .html, .docx… creados) y sus
mejores fragmentos. Pesan más los mensajes que crean documentos y las sesiones
cuyo título comparte palabras con la pregunta; pesan menos las sesiones de
/recordar, que solo repiten lo que encontraron en otras.

Deja fuera las conversaciones de las tareas programadas (--con-tareas las incluye).
Quien lee los resultados (Claude con /recordar) decide cuáles responden de verdad.
"""
import argparse
import datetime as dt
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import (DECISIONES, LIMITE_TEXTO, MEM, NOMBRE, PROYECTO_TAREA,  # noqa: E402
                   conectar)

PALABRAS_VACIAS = set("""
a al algo ante antes como con contra cual cuales cuando de del desde donde dos e el ella
ellas ellos en entre era es esa ese eso esta este esto estos estas fue fueron ha han hay
hasta la las le les lo los mas me mi mis muy nada ni no nos nosotros o os otra otro para
pero poco por porque que quien se ser si sin sobre son su sus tambien te tu tus un una
uno unos unas y ya yo hablamos hablar dijimos decir dime cual cuales cuanto cuanta
cuantos cuantas quedamos quedo vez veces tema temas algun alguna
""".split())


def raiz(palabra: str) -> str:
    """Recorte simple para que 'decidimos' encuentre 'decidió' y 'precio' encuentre 'precios'."""
    if palabra.isdigit():
        return palabra
    if len(palabra) > 6:
        return palabra[:6]   # "control" -> "contro" (con 5 encontraba "contraseña")
    if len(palabra) > 4:
        return palabra[:-1]
    return palabra


MESES = ("enero febrero marzo abril mayo junio julio agosto septiembre octubre "
         "noviembre diciembre").split()
DIAS = "lunes martes miércoles jueves viernes sábado domingo".split()
RELATIVAS = {"hoy": 0, "mañana": 1, "ayer": -1}


def fechas_relativas(pregunta: str, hoy: dt.date):
    """Convierte "hoy", "mañana" y "ayer" de la pregunta en fechas (relativas a hoy).

    "la reunión de mañana", preguntado el 17-12, es la del viernes 18-12: las
    conversaciones la nombran por fecha, no como "mañana".
    """
    texto = pregunta.lower()
    fechas = []
    if "pasado mañana" in texto:
        fechas.append(hoy + dt.timedelta(days=2))
        texto = texto.replace("pasado mañana", "")
    for palabra, dias in RELATIVAS.items():
        if re.search(rf"\b{palabra}\b", texto):
            fechas.append(hoy + dt.timedelta(days=dias))
    return fechas


def terminos_fecha(fecha: dt.date):
    """Formas en que una fecha aparece escrita: 18-12, 18/12, 2026-12-18, 18 de diciembre…"""
    return [f'"{fecha.day} {fecha.month}"', f'"{fecha.day:02d} {fecha.month:02d}"',
            f'"{fecha:%Y %m %d}"', f'"{fecha.day} de {MESES[fecha.month - 1]}"',
            f'"{sin_tildes(DIAS[fecha.weekday()])} {fecha.day}"']


def consulta_fts(pregunta: str, hoy: dt.date = None) -> str:
    palabras = re.findall(r"\w+", pregunta.lower(), flags=re.U)
    utiles = [p for p in palabras
              if (p.isdigit() or len(p) >= 3) and p not in PALABRAS_VACIAS]
    # Las palabras cortas van exactas: "ano"* encontraría "anotado".
    terminos = [f'"{raiz(p)}"*' if len(p) > 4 and not p.isdigit() else f'"{p}"'
                for p in utiles]
    for fecha in fechas_relativas(pregunta, hoy or dt.date.today()):
        terminos += terminos_fecha(fecha)
    return " OR ".join(dict.fromkeys(terminos))


def fechas_en_texto(texto: str, escrito: dt.date, fechas) -> set:
    """De las fechas buscadas, cuáles nombra el texto.

    Vale escrita ("18-12", "2026-12-18", "18 de diciembre") o relativa al día en que se
    escribió el texto: "mañana", escrito el 17-12, es el 18-12. Devuelve un conjunto
    vacío si el texto no nombra ninguna. Si nombra otra fecha relativa, la incluye
    también, para saber que habla de otro día.
    """
    bajo = texto.lower()
    nombradas = set()
    for f in fechas:
        if (re.search(rf"(?<![\d/-])0?{f.day}[-/]0?{f.month}(?![\d])", bajo)
                or f"{f:%Y-%m-%d}" in bajo
                or re.search(rf"\b{f.day} de {MESES[f.month - 1]}\b", bajo)):
            nombradas.add(f)
    if escrito:
        relativas = fechas_relativas(bajo, escrito)
        nombradas.update(relativas)
    return nombradas


def pregunta_con_fechas(pregunta: str, hoy: dt.date) -> str:
    """La pregunta con las fechas relativas escritas, para la búsqueda por significado."""
    fechas = fechas_relativas(pregunta, hoy)
    if not fechas:
        return pregunta
    return pregunta + " (" + ", ".join(
        f"{DIAS[f.weekday()]} {f.day:02d}-{f.month:02d}" for f in fechas) + ")"


# En decisiones.md todas las líneas son decisiones: estas palabras no distinguen nada.
VACIAS_DECISION = set("""
decidimos decidio decidi decidir decidido decidida decision decisiones acordamos acordo
acuerdo acuerdos quedamos quedo definimos definio resolvimos
""".split())


def sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower())
                   if unicodedata.category(c) != "Mn")


def por_decisiones(pregunta, limite, desde, hasta):
    """Líneas de decisiones.md que comparten palabras con la pregunta.

    Devuelve [(línea_número, texto, coincidencias)], las que más coinciden primero.
    """
    if not DECISIONES.exists():
        return []
    palabras = re.findall(r"\w+", sin_tildes(pregunta), flags=re.U)
    raices = {raiz(p) for p in palabras
              if (p.isdigit() or len(p) >= 3) and p not in PALABRAS_VACIAS
              and p not in VACIAS_DECISION}
    if not raices:
        return []
    hallazgos = []
    for n, linea in enumerate(DECISIONES.read_text(encoding="utf-8").splitlines(), 1):
        if not linea.startswith("- "):
            continue
        fecha = linea[2:12]
        if (desde and fecha < desde) or (hasta and fecha > hasta):
            continue
        texto = set(re.findall(r"\w+", sin_tildes(linea), flags=re.U))
        puntos = sum(1 for r in raices if any(w.startswith(r) for w in texto))
        if puntos:
            hallazgos.append((n, linea[2:].strip(), puntos))
    hallazgos.sort(key=lambda h: (-h[2], -h[0]))   # más coincidencias; a igualdad, la más nueva
    return hallazgos[:limite]


# --- Documentos creados -------------------------------------------------------------

URL_DOC = re.compile(
    r"https?://(?:docs\.google\.com|drive\.google\.com|claude\.ai/(?:artifact|public/artifacts))"
    r"/[^\s)\]>»\"'`]+")
ENLACE_MD = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
# Archivos de la propia memoria (conversaciones guardadas): no son documentos creados.
ARCHIVO_MEMORIA = re.compile(r"\d{4}-\d{2}-\d{2}_[\w\-]+_[0-9a-f]{8}\.md$|resumen\.md$|rumbo\.md$|"
                             r"decisiones\.md$|indice\.md$")
ARCHIVO_DOC = re.compile(r"[\w\-./\\:]*\w\.(?:md|html|docx|xlsx|pptx|pdf|csv)\b", re.I)
# Palabras con que Claude cuenta que hizo un documento ("Creé el Google Doc…", "Aquí está…").
VERBO_CREAR = re.compile(
    r"\b(cre[eéoó]|creado|creada|creamos|hice|arm[eéoó]|dej[eé]|publiqu[eé]|sub[ií]|"
    r"escrib[ií]|guard[eé]|gener[eé]|qued[oó]|aqu[ií] est[aá]n?|listo|lista)\b", re.I)
# Si la pregunta usa estas palabras, los documentos creados pesan todavía más.
PIDE_DOCUMENTO = re.compile(
    r"\b(doc|docs|documento|documentos|archivo|archivos|enlace|link|planilla|presentaci[oó]n|"
    r"artifact|artefacto|p[aá]gina|informe|minuta|hoja)\b", re.I)


def documentos(texto: str):
    """Documentos que un mensaje de Claude crea o enlaza.

    Devuelve [(índice de línea, nombre, enlace o ruta, creado)] sin repetir enlaces;
    creado=True si la línea dice que se hizo ("Creé…", "Aquí está…").
    """
    salida, vistos = [], set()
    for i, linea in enumerate(texto.split("\n")):
        creado = bool(VERBO_CREAR.search(linea))
        nombres = {u: n for n, u in ENLACE_MD.findall(linea)}
        for url in URL_DOC.findall(linea):
            if url not in vistos:
                vistos.add(url)
                salida.append((i, nombres.get(url, ""), url, creado))
        if creado:   # archivos: solo si la misma línea dice que se crearon
            for ruta in ARCHIVO_DOC.findall(linea):
                ruta = ruta.strip("./")
                if (ruta and ruta not in vistos and "://" not in ruta
                        and not ARCHIVO_MEMORIA.search(ruta)):
                    vistos.add(ruta)
                    salida.append((i, "", ruta, True))
    return salida


def sin_repetidos(docs):
    """Quita "fuentes.md" si también está "linkedin/fuentes.md" (el mismo archivo)."""
    rutas = [d[1] for d in docs if "://" not in d[1]]
    def nombre(r):
        return re.split(r"[\\/]", r)[-1].lower()
    return [d for d in docs if "://" in d[1] or not any(
        o != d[1] and len(o) > len(d[1]) and nombre(o) == nombre(d[1]) for o in rutas)]


def peso_documentos(texto: str, rol: str, pide_doc: bool) -> float:
    """Multiplica el puntaje de un mensaje según los documentos que crea."""
    if rol != "claude":
        return 1.0
    docs = documentos(texto)
    # Si la pregunta no pide un documento, el peso es menor: que no tape lo que se conversó.
    if any(d[3] and d[2].startswith("http") for d in docs):
        return 3.0 if pide_doc else 1.3     # enlace a un Doc o artifact recién hecho
    if any(d[3] for d in docs):
        return 2.0 if pide_doc else 1.15    # archivo creado
    if docs:
        return 1.2 if pide_doc else 1.05    # solo menciona un enlace
    return 1.0


def por_palabra_clave(con, pregunta, limite, desde, hasta, con_tareas=False, hoy=None):
    fts = consulta_fts(pregunta, hoy)
    if not fts:
        return []
    sql = ("SELECT t.id, t.ts, t.proyecto, t.rol, t.archivo, t.linea, "
           "snippet(turnos_fts, 0, '«', '»', ' … ', 40) "
           "FROM turnos_fts JOIN turnos t ON t.id = turnos_fts.rowid "
           "WHERE turnos_fts MATCH ?")
    args = [fts]
    if not con_tareas:
        sql += " AND t.proyecto != ?"
        args.append(PROYECTO_TAREA)
    if desde:
        sql += " AND t.ts >= ?"
        args.append(desde)
    if hasta:
        sql += " AND t.ts < ?"
        args.append(hasta + "T99")
    sql += " ORDER BY bm25(turnos_fts) LIMIT ?"
    args.append(limite)
    return con.execute(sql, args).fetchall()


def fusionar(listas, k=60):
    """Combina rankings (fusión RRF): sube lo que aparece alto en varias búsquedas.

    listas: {"clave": [...], "significado": [...]}. Devuelve (fila, fuentes, similitud, puntos).
    """
    puntos, filas, fuentes, sims = {}, {}, {}, {}
    for nombre, lista in listas.items():
        for pos, fila in enumerate(lista):
            tid = fila[0]
            puntos[tid] = puntos.get(tid, 0) + 1 / (k + pos + 1)
            filas.setdefault(tid, fila[:7])
            fuentes.setdefault(tid, []).append(nombre)
            if nombre == "significado":
                sims[tid] = fila[7]
    orden = sorted(puntos, key=puntos.get, reverse=True)
    return [(filas[t], fuentes[t], sims.get(t), puntos[t]) for t in orden]


# --- Agrupar por sesión ---------------------------------------------------------------

def sesiones_de_recordar(con):
    """Sesiones donde se usó /recordar: repiten lo que encontraron en otras."""
    return {r[0] for r in con.execute(
        "SELECT DISTINCT sesion FROM turnos WHERE rol = 'usuario' "
        "AND texto LIKE '%<command-name>/recordar</command-name>%'")}


def dia(ts: str):
    try:
        return dt.date.fromisoformat(ts[:10])
    except Exception:
        return None


def agrupar(con, resultados, pregunta, hoy=None):
    """Junta los mensajes hallados por sesión y ordena las sesiones.

    Puntaje de la sesión = mejor mensaje + la mitad del segundo + un cuarto del tercero…
    (cada mensaje ya multiplicado por sus documentos creados, y por 1,5 si nombra el día
    por el que se pregunta), por el título si comparte palabras con la pregunta (o por
    0,7 si el título habla de otro día), y por 0,3 si es una sesión de /recordar.
    """
    hoy = hoy or dt.date.today()
    if not resultados:
        return []
    ids = [r[0][0] for r in resultados]
    marcas = ",".join("?" * len(ids))
    extra = {r[0]: (r[1], r[2]) for r in con.execute(
        f"SELECT id, sesion, texto FROM turnos WHERE id IN ({marcas})", ids)}
    pide_doc = bool(PIDE_DOCUMENTO.search(pregunta))
    raices = {raiz(p) for p in re.findall(r"\w+", sin_tildes(pregunta), flags=re.U)
              if (p.isdigit() or len(p) >= 3) and p not in PALABRAS_VACIAS}
    recordar = sesiones_de_recordar(con)
    fechas = set(fechas_relativas(pregunta, hoy))

    grupos = {}
    for fila, fuentes, sim, puntos in resultados:
        sesion, texto = extra.get(fila[0], ("", ""))
        clave = sesion or fila[4]            # sin id de sesión: agrupa por archivo
        peso = peso_documentos(texto, fila[3], pide_doc)
        if fechas and fechas & fechas_en_texto(texto, dia(fila[1]), fechas):
            peso *= 1.5                      # habla del día por el que se pregunta
        grupos.setdefault(clave, []).append((puntos * peso, fila, fuentes, sim))

    salida = []
    for sesion, items in grupos.items():
        items.sort(key=lambda x: x[0], reverse=True)
        total = sum(p * 0.5 ** i for i, (p, *_rest) in enumerate(items))
        fila = con.execute("SELECT titulo FROM sesiones WHERE sesion=?", (sesion,)).fetchone()
        titulo = fila[0] if fila and fila[0] else ""
        dias_titulo = fechas_en_texto(titulo, dia(min(i[1][1] for i in items)), fechas)
        if fechas and dias_titulo and not fechas & dias_titulo:
            total *= 0.7     # el título habla de otro día ("reunión de hoy" del 17 ≠ 18-12)
        elif titulo and raices:
            palabras = set(re.findall(r"\w+", sin_tildes(titulo), flags=re.U))
            iguales = sum(1 for r in raices if any(w.startswith(r) for w in palabras))
            total *= 1 + 0.15 * iguales
        if sesion in recordar:
            total *= 0.3
        salida.append((total, sesion, titulo, items))
    salida.sort(key=lambda x: x[0], reverse=True)
    return salida


def detalle_sesion(con, sesion):
    """Archivos (con su carpeta), fechas y documentos de toda la sesión."""
    archivos = con.execute(
        "SELECT archivo, proyecto, MIN(ts), MAX(ts), COUNT(*) FROM turnos WHERE sesion=? "
        "GROUP BY archivo ORDER BY MIN(ts)", (sesion,)).fetchall()
    carpetas = []
    for archivo, proyecto, *_ in archivos:
        carpeta = ""
        try:
            with open(MEM / archivo, encoding="utf-8") as f:
                for _, linea in zip(range(6), f):
                    if linea.startswith("Carpeta: "):
                        carpeta = linea[9:].strip()
                        break
        except Exception:
            pass
        carpetas.append((archivo, proyecto, carpeta))
    docs, vistos = [], set()
    for archivo, linea, texto in con.execute(
            "SELECT archivo, linea, texto FROM turnos WHERE sesion=? AND rol='claude' "
            "ORDER BY ts", (sesion,)):
        guardado = texto[:LIMITE_TEXTO].count("\n")   # el archivo guarda el texto recortado
        for i, nombre, enlace, creado in documentos(texto):
            if enlace in vistos:
                continue
            vistos.add(enlace)
            docs.append((nombre, enlace, creado, archivo, linea + 2 + i if i <= guardado else linea))
    quedan = {d[1] for d in sin_repetidos([(d[0], d[1]) for d in docs])}
    docs = [d for d in docs if d[1] in quedan]
    docs.sort(key=lambda d: (not d[2], not d[1].startswith("http")))   # creados y enlaces primero
    inicio = min((a[2] for a in archivos), default="")
    fin = max((a[3] for a in archivos), default="")
    total = sum(a[4] for a in archivos)
    return carpetas, docs, inicio, fin, total


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("pregunta")
    ap.add_argument("--n", type=int, default=6, help="cuántas sesiones mostrar")
    ap.add_argument("--fragmentos", type=int, default=3, help="fragmentos por sesión")
    ap.add_argument("--desde", help="AAAA-MM-DD")
    ap.add_argument("--hasta", help="AAAA-MM-DD (incluido)")
    ap.add_argument("--solo-clave", action="store_true", help="sin búsqueda por significado")
    ap.add_argument("--con-tareas", action="store_true",
                    help="incluir las conversaciones de las tareas programadas")
    ap.add_argument("--hoy", help="AAAA-MM-DD: fecha desde la que se leen 'hoy', 'mañana' "
                    "y 'ayer' (por omisión, hoy)")
    ap.add_argument("--puntajes", action="store_true", help="mostrar el puntaje de cada sesión")
    a = ap.parse_args()
    hoy = dt.date.fromisoformat(a.hoy) if a.hoy else dt.date.today()

    candidatos = max(60, a.n * 10)   # muchos mensajes: después se juntan por sesión
    con = conectar()
    listas = {"clave": por_palabra_clave(con, a.pregunta, candidatos, a.desde, a.hasta,
                                         a.con_tareas, hoy)}
    modo = "palabra clave"
    if not a.solo_clave:
        try:
            import significado
            if significado.disponible():
                significado.indexar_pendientes(con)
                listas["significado"] = significado.buscar(
                    con, pregunta_con_fechas(a.pregunta, hoy), candidatos, a.desde, a.hasta,
                    con_tareas=a.con_tareas)
                modo = "palabra clave + significado"
            else:
                modo += " (búsqueda por significado: no instalada)"
        except Exception as e:  # si falla el modelo, igual responde por palabra clave
            modo += f" (búsqueda por significado falló: {e.__class__.__name__})"
    sesiones = agrupar(con, fusionar(listas), a.pregunta, hoy)[:a.n]

    decisiones = por_decisiones(a.pregunta, 5, a.desde, a.hasta)

    print(f'Búsqueda: "{a.pregunta}"')
    fechas = fechas_relativas(a.pregunta, hoy)
    if fechas:
        modo += "; fechas: " + ", ".join(
            f"{DIAS[f.weekday()]} {f:%Y-%m-%d}" for f in fechas)
    print(f"Modo: {modo}, agrupado por sesión\n")
    if decisiones:
        print(f"DECISIONES REGISTRADAS ({DECISIONES.name}; si se contradicen, manda la más nueva)")
        for n, linea, puntos in decisiones:
            print(f"   {DECISIONES.as_posix()}:{n}  ({puntos} palabra{'s' if puntos > 1 else ''})")
            print(f"   {linea}\n")
        print("CONVERSACIONES (una entrada por sesión, la más pertinente primero)")
    if not sesiones:
        con.close()
        print("SIN RESULTADOS" + (" en las conversaciones" if decisiones else ""))
        return
    for i, (puntaje, sesion, titulo, items) in enumerate(sesiones, 1):
        carpetas, docs, inicio, fin, total = detalle_sesion(con, sesion)
        nombre = f"«{titulo}»" if titulo else "(sin título guardado)"
        horas = f"{inicio[:10]} {inicio[11:16]}–" + (fin[11:16] if fin[:10] == inicio[:10]
                                                     else f"{fin[:10]} {fin[11:16]}")
        print(f"{i}. {nombre} · sesión {sesion[:8]} · {horas} · {total} mensajes"
              + (f" · puntaje {puntaje * 1000:.1f}" if a.puntajes else ""))
        if len(carpetas) > 1:
            print(f"   Pasó por {len(carpetas)} carpetas (un archivo por carpeta):")
        for archivo, proyecto, carpeta in carpetas:
            print(f"   - {(MEM / archivo).as_posix()}" + (f"  (Carpeta: {carpeta})" if carpeta else ""))
        if docs:
            print("   Documentos:")
            for nombre_doc, enlace, creado, archivo, linea in docs[:5]:
                tipo = "creado" if creado else "mencionado"
                titulo_doc = f"{nombre_doc} — " if nombre_doc else ""
                print(f"   · [{tipo}] {titulo_doc}{enlace}")
                print(f"     {(MEM / archivo).as_posix()}:{linea}")
            if len(docs) > 5:
                print(f"   · … y {len(docs) - 5} más")
        print("   Fragmentos:")
        for _, fila, fuentes, sim in items[:a.fragmentos]:
            _, ts, proyecto, rol, archivo, linea, frag = fila
            quien = NOMBRE if rol == "usuario" else "Claude"
            hallado = " + ".join(fuentes)
            if sim is not None:
                hallado += f" ({sim:.2f})"
            print(f"   · {ts[11:16]} · {proyecto} · {quien} · por {hallado}")
            print(f"     {(MEM / archivo).as_posix()}:{linea}")
            print(f"     {' '.join(frag.split())}")
        print()
    con.close()


if __name__ == "__main__":
    main()
