"""Busca en la memoria y muestra los mejores fragmentos con fecha, archivo y línea.

Uso:
  python -I $HOME/.claude/memoria/scripts/buscar.py "¿qué decidimos sobre precios?"
  python -I .../buscar.py "precios" --n 12 --desde 2026-06-01 --hasta 2026-06-30

Combina dos búsquedas: por palabra clave (aproxima plurales y conjugaciones
recortando las palabras) y por significado (modelo local, ver significado.py).
Quien lee los resultados (Claude con /recordar) decide cuáles responden de verdad.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import MEM, NOMBRE, conectar  # noqa: E402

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


def consulta_fts(pregunta: str) -> str:
    palabras = re.findall(r"\w+", pregunta.lower(), flags=re.U)
    utiles = [p for p in palabras
              if (p.isdigit() or len(p) >= 3) and p not in PALABRAS_VACIAS]
    # Las palabras cortas van exactas: "ano"* encontraría "anotado".
    terminos = [f'"{raiz(p)}"*' if len(p) > 4 and not p.isdigit() else f'"{p}"'
                for p in utiles]
    return " OR ".join(dict.fromkeys(terminos))


def por_palabra_clave(con, pregunta, limite, desde, hasta):
    fts = consulta_fts(pregunta)
    if not fts:
        return []
    sql = ("SELECT t.id, t.ts, t.proyecto, t.rol, t.archivo, t.linea, "
           "snippet(turnos_fts, 0, '«', '»', ' … ', 40) "
           "FROM turnos_fts JOIN turnos t ON t.id = turnos_fts.rowid "
           "WHERE turnos_fts MATCH ?")
    args = [fts]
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

    listas: {"clave": [...], "significado": [...]}. Devuelve (fila, fuentes, similitud).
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
    return [(filas[t], fuentes[t], sims.get(t)) for t in orden]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("pregunta")
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--desde", help="AAAA-MM-DD")
    ap.add_argument("--hasta", help="AAAA-MM-DD (incluido)")
    ap.add_argument("--solo-clave", action="store_true", help="sin búsqueda por significado")
    a = ap.parse_args()

    con = conectar()
    listas = {"clave": por_palabra_clave(con, a.pregunta, a.n * 2, a.desde, a.hasta)}
    modo = "palabra clave"
    if not a.solo_clave:
        try:
            import significado
            if significado.disponible():
                significado.indexar_pendientes(con)
                listas["significado"] = significado.buscar(
                    con, a.pregunta, a.n * 2, a.desde, a.hasta)
                modo = "palabra clave + significado"
            else:
                modo += " (búsqueda por significado: no instalada)"
        except Exception as e:  # si falla el modelo, igual responde por palabra clave
            modo += f" (búsqueda por significado falló: {e.__class__.__name__})"
    con.close()
    resultados = fusionar(listas)[:a.n]

    print(f'Búsqueda: "{a.pregunta}"')
    print(f"Modo: {modo}\n")
    if not resultados:
        print("SIN RESULTADOS")
        return
    for i, (fila, fuentes, sim) in enumerate(resultados, 1):
        _, ts, proyecto, rol, archivo, linea, frag = fila
        quien = NOMBRE if rol == "usuario" else "Claude"
        hallado = " + ".join(fuentes)
        if sim is not None:
            hallado += f" ({sim:.2f})"
        print(f"{i}. {ts[:10]} {ts[11:16]} · {proyecto} · {quien} · por {hallado}")
        print(f"   {(MEM / archivo).as_posix()}:{linea}")
        print(f"   {' '.join(frag.split())}\n")


if __name__ == "__main__":
    main()
