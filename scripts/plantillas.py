r"""Plantillas: cómo se guardan en GitHub las piezas que dependen de cada persona.

Las skills /recordar y /anotar, las tareas programadas y los hooks llevan el
nombre de la persona y rutas de su computador. En el repositorio se guardan
con estas marcas en su lugar:

  {{NOMBRE}}       nombre de la persona (config.json)
  {{PYTHON}}       ruta de python.exe, con /                (config.json)
  {{MEMORIA}}      carpeta de la memoria, con /             C:/Users/x/.claude/memoria
  {{MEMORIA_WIN}}  la misma carpeta, con \                  C:\Users\x\.claude\memoria
  {{DESDE}}        fecha de la conversación más antigua     (config.json, DD-MM-AAAA)

rellenar() cambia las marcas por los datos de la persona (lo usa instalar.py).
vaciar() hace lo contrario (lo usa actualizar_copias.py antes de subir a GitHub).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import MEM, leer_config  # noqa: E402

# Un comando completo dentro de una plantilla: {{PYTHON}} -I {{MEMORIA}}/scripts/algo.py
RE_COMANDO = re.compile(r"\{\{PYTHON\}\} -I \{\{MEMORIA\}\}/scripts/([\w\-]+\.py)")


def comillas(ruta: str) -> str:
    """Pone comillas solo si la ruta tiene espacios (por ejemplo C:/Users/Ana María)."""
    return f'"{ruta}"' if " " in ruta else ruta


def valores(config: dict | None = None) -> dict:
    config = leer_config() if config is None else config
    return {
        "NOMBRE": str(config.get("nombre") or "").strip(),
        "PYTHON": str(config.get("python") or "").replace("\\", "/"),
        "MEMORIA": MEM.as_posix(),
        "MEMORIA_WIN": str(MEM),
        "DESDE": str(config.get("memoria_desde") or "").strip(),
    }


def comando(script: str, v: dict) -> str:
    """Comando para correr un script de la memoria, listo para un hook o una skill."""
    return f"{comillas(v['PYTHON'])} -I {comillas(v['MEMORIA'] + '/scripts/' + script)}"


def rellenar(texto: str, v: dict) -> str:
    vacios = [k for k in v if not v[k] and "{{" + k + "}}" in texto]
    if vacios:
        raise ValueError(f"Faltan datos para la plantilla: {', '.join(vacios)}")
    texto = RE_COMANDO.sub(lambda m: comando(m.group(1), v), texto)
    for clave, valor in v.items():
        texto = texto.replace("{{" + clave + "}}", valor)
    return texto


def vaciar(texto: str, v: dict) -> str:
    if v["PYTHON"]:
        scripts = v["MEMORIA"] + "/scripts/"
        ruta = re.escape(scripts) + r"([\w\-]+\.py)"
        if " " in scripts:
            ruta = '"' + ruta + '"'
        texto = re.sub(re.escape(comillas(v["PYTHON"])) + " -I " + ruta,
                       lambda m: "{{PYTHON}} -I {{MEMORIA}}/scripts/" + m.group(1), texto)
        texto = texto.replace(v["PYTHON"], "{{PYTHON}}")
    texto = texto.replace(v["MEMORIA"], "{{MEMORIA}}")
    texto = texto.replace(v["MEMORIA_WIN"], "{{MEMORIA_WIN}}")
    if v["DESDE"]:
        texto = texto.replace(v["DESDE"], "{{DESDE}}")
    if v["NOMBRE"]:
        texto = re.sub(r"(?<!\w)" + re.escape(v["NOMBRE"]) + r"(?!\w)", "{{NOMBRE}}", texto)
    return texto


def recorrer(obj, funcion):
    """Aplica funcion a cada texto dentro de un JSON ya leído (para los hooks)."""
    if isinstance(obj, str):
        return funcion(obj)
    if isinstance(obj, list):
        return [recorrer(x, funcion) for x in obj]
    if isinstance(obj, dict):
        return {k: recorrer(x, funcion) for k, x in obj.items()}
    return obj
