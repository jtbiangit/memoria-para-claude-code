"""Repaso compacto de las conversaciones de un período, para leer de una vez.

Lo usan el sueño semanal (--dias 7) y el reporte diario (--hoy): en vez de abrir
todos los archivos, leen este repaso y abren un archivo solo para ver el detalle.
Cada mensaje trae su línea, así que archivo:línea sirve como cita.
Deja fuera las conversaciones de las tareas programadas.

Uso:
  python -I $HOME/.claude/memoria/scripts/repaso.py --dias 7
  python -I .../repaso.py --hoy
  python -I .../repaso.py --desde 2026-12-01 --hasta 2026-12-07
  --max 60000   tope de caracteres; si se pasa, recorta todos los mensajes por igual
"""
import argparse
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import NOMBRE, PROYECTO_TAREA, conectar  # noqa: E402

LARGO_PERSONA = 600   # caracteres por mensaje de la persona, antes de recortar por el tope
LARGO_CLAUDE = 400    # caracteres por respuesta de Claude
MINIMO = 60           # nunca recortar un mensaje a menos que esto


def corto(texto: str, largo: int) -> str:
    texto = " ".join(texto.split())
    return texto if len(texto) <= largo else texto[:largo].rstrip() + " […]"


def armar(filas, factor: float) -> str:
    """Arma el repaso agrupado por conversación, con los mensajes recortados según factor."""
    grupos = {}
    for ts, proyecto, rol, archivo, linea, texto in filas:
        grupos.setdefault(archivo, (ts, proyecto, []))[2].append((ts, rol, linea, texto))
    partes = []
    for archivo, (ts, proyecto, mensajes) in sorted(grupos.items(), key=lambda g: g[1][0]):
        partes.append(f"\n## {ts[:10]} · {proyecto} · {archivo}")
        for ts_m, rol, linea, texto in mensajes:
            quien = NOMBRE if rol == "usuario" else "Claude"
            largo = max(MINIMO, int((LARGO_PERSONA if rol == "usuario" else LARGO_CLAUDE) * factor))
            partes.append(f"- {ts_m[11:16]} · {quien} · línea {linea}: {corto(texto, largo)}")
    return "\n".join(partes)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Repaso compacto de las conversaciones de un período.")
    ap.add_argument("--dias", type=int, help="los últimos N días, hoy incluido")
    ap.add_argument("--hoy", action="store_true", help="solo hoy")
    ap.add_argument("--desde", help="AAAA-MM-DD")
    ap.add_argument("--hasta", help="AAAA-MM-DD (incluido)")
    ap.add_argument("--max", type=int, default=60000, help="tope de caracteres (60.000)")
    a = ap.parse_args()

    hoy = dt.date.today()
    if a.hoy:
        desde = hasta = hoy.isoformat()
    elif a.dias:
        desde, hasta = (hoy - dt.timedelta(days=a.dias - 1)).isoformat(), hoy.isoformat()
    elif a.desde:
        desde, hasta = a.desde, a.hasta or hoy.isoformat()
    else:
        ap.error("indica --dias N, --hoy o --desde AAAA-MM-DD")

    con = conectar()
    filas = con.execute(
        "SELECT ts, proyecto, rol, archivo, linea, texto FROM turnos "
        "WHERE ts >= ? AND ts < ? AND proyecto != ? ORDER BY ts",
        (desde, hasta + "T99", PROYECTO_TAREA)).fetchall()
    apartadas = con.execute(
        "SELECT COUNT(DISTINCT sesion) FROM turnos WHERE ts >= ? AND ts < ? AND proyecto = ?",
        (desde, hasta + "T99", PROYECTO_TAREA)).fetchone()[0]
    con.close()

    periodo = desde if desde == hasta else f"del {desde} al {hasta}"
    conversaciones = len({f[3] for f in filas})
    print(f"Repaso {periodo} · {conversaciones} conversaciones · {len(filas)} mensajes"
          + (f" · {apartadas} de tareas programadas fuera" if apartadas else ""))
    if not filas:
        print("No hay conversaciones en ese período.")
        return

    cabida = a.max - 400   # lo que queda para los mensajes, después de los avisos de arriba
    texto, factor = armar(filas, 1.0), 1.0
    while len(texto) > cabida and factor > 0.05:
        factor *= 0.8
        texto = armar(filas, factor)
    if factor < 1.0:
        print(f"Mensajes recortados para caber en {a.max:,} caracteres".replace(",", ".")
              + ": para el detalle, abre el archivo en la línea indicada.")
    if len(texto) > cabida:
        texto = texto[:cabida] + "\n\n[…el repaso sigue: acorta el período para ver el resto]"
    print(texto)


if __name__ == "__main__":
    main()
