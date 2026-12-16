# Memoria permanente para Claude Code

Hace que Claude Code se acuerde de tus conversaciones anteriores:
- **Guarda cada conversación** en tu computador, en archivos que se pueden leer.
- **`/recordar <pregunta>`** busca en todo lo conversado, por palabra clave y por significado, y responde con la fecha y el archivo de donde lo sacó. Si no encuentra nada, lo dice.
- **`/anotar <algo>`** guarda cada cosa en **un solo lugar**: las decisiones, para siempre en un **registro de decisiones** (`decisiones.md`, que `/recordar` revisa primero); lo de un proyecto, en su página de la wiki; y lo general o los recordatorios, en un **resumen corto** (máx. 2.000 caracteres) que Claude lee al empezar cada sesión.
- **Una wiki por proyecto** (`entidades/`): una página por proyecto, persona o tema, con su **estado actual** (lo vigente) y su **registro** (el historial, donde solo se agregan líneas). Al empezar cada sesión Claude lee solo el **índice** (máx. 1.500 caracteres) y abre la página que la conversación necesita. Así la memoria crece sin llenar el resumen. Idea de la "wiki para modelos de lenguaje" de Karpathy, tal como la usa Cole Medin en su segundo cerebro.
- **`/entrevista`** te hace preguntas y arma tu **rumbo** (`rumbo.md`, máx. 1.500 caracteres): tu misión, metas, proyectos activos, desafíos y cómo prefieres trabajar. Claude lo lee al empezar cada sesión, así sabe hacia dónde vas y no solo lo que decidiste.
- **`/terminado`**: en tareas grandes, Claude define al inicio de 3 a 5 criterios comprobables de "listo" y al final revisa cada uno con evidencia antes de decir que terminó.
- Una **tarea programada**, el **sueño semanal**: lee un repaso compacto de la semana, pone al día las decisiones, la wiki y el resumen, y deja una **revisión de problemas** (contradicciones, recordatorios vencidos, compromisos que chocan, proyectos sin movimiento) en `revisiones/`.
- **Aviso al abrir:** al empezar cada sesión la memoria se revisa en un instante. Si algo falla (no guarda, hay errores recientes, el sueño no corrió), Claude te lo dice en una línea.

Cada persona tiene **su propia memoria, separada**, en su propio computador. Nada sale de tu computador: el modelo que busca por significado funciona sin internet. Lo único que hay en este repositorio es el código, nunca conversaciones.

Las instrucciones son para Windows. Se necesita Claude Code (la app de Claude, pestaña Code, o la terminal).

## Instalar
Todo se escribe en **PowerShell** (búscalo en el menú Inicio). Copia cada línea, pégala y presiona Enter. Antes, abre Claude Code al menos una vez.

1. **Instala Python 3.11:**
   ```
   winget install Python.Python.3.11
   ```
   Cierra PowerShell y ábrelo de nuevo. Para comprobar, escribe `python --version`: tiene que decir `Python 3.11…`.

2. **Baja el código.** Tiene que quedar en la carpeta `memoria`, dentro de `.claude`, en tu usuario (por ejemplo `C:\Users\tu_usuario\.claude\memoria`). La carpeta `memoria` no debe existir todavía. Elige una de estas dos formas:
   - **Con un ZIP (la más simple):** en `https://github.com/jtbiangit/memoria-para-claude-code`, botón verde **Code** → **Download ZIP**. Queda en tu carpeta Descargas. Después:
     ```
     Expand-Archive $HOME\Downloads\memoria-para-claude-code-main.zip $HOME\Downloads\memoria-zip
     ```
     ```
     Move-Item $HOME\Downloads\memoria-zip\memoria-para-claude-code-main $HOME\.claude\memoria
     ```
   - **Con git** (así después recibes las mejoras con un solo comando):
     ```
     winget install Git.Git
     ```
     Cierra y abre PowerShell, y luego:
     ```
     git clone https://github.com/jtbiangit/memoria-para-claude-code.git $HOME\.claude\memoria
     ```

3. **Instala la memoria:**
   ```
   python -I $HOME\.claude\memoria\scripts\instalar.py
   ```
   Te pregunta tu nombre (así te va a nombrar Claude) y si quieres agregar las conversaciones de Claude Code que ya tienes. Después baja el modelo de búsqueda (~240 MB, una sola vez). Al terminar dice "Listo" o explica qué falta.

4. **Cierra Claude y ábrelo de nuevo.** La memoria empieza a funcionar en las sesiones nuevas.

5. **Crea la tarea programada (el sueño semanal).** `instalar.py` dejó el texto listo, con tu nombre y tus rutas. Ábrelo con:
   ```
   notepad $HOME\.claude\memoria\tareas-para-crear.txt
   ```
   Copia todo el texto, pégalo en una sesión nueva de Claude Code y envíalo: Claude crea la tarea.

6. **Revisa que todo funcione.** Conversa un poco con Claude y después escribe:
   ```
   python -I $HOME\.claude\memoria\scripts\estado.py
   ```
   Tiene que terminar en "TODO BIEN". Prueba también `/recordar` y `/anotar` en Claude Code.

7. **Arma tu rumbo.** En Claude Code escribe `/entrevista` y contesta las preguntas. Toma unos 10 minutos.

También puedes abrir Claude Code y pedirle: "instala la memoria siguiendo el LEEME de ~/.claude/memoria".

### Qué hace `instalar.py`
- Guarda tu nombre en `config.json`.
- Instala los paquetes de Python y baja el modelo de búsqueda a `modelos/`.
- Crea tu `resumen.md`, `decisiones.md` y la wiki desde los archivos de `inicio/`, si no existen, y, si quieres, agrega tus conversaciones anteriores.
- Copia `/recordar`, `/anotar`, `/entrevista` y `/terminado` a `~/.claude/skills/` con tu nombre y tus rutas.
- Agrega los dos hooks y `cleanupPeriodDays` a `~/.claude/settings.json`, **sin borrar** nada de lo que ya tenías. Si `cleanupPeriodDays` ya existía, lo deja como estaba.
- Antes de cambiar un archivo que ya existía, guarda una copia en `estado\respaldos\`.

Lo puedes correr las veces que quieras: no duplica nada ni borra tu memoria.

## Recibir mejoras
- **Si lo bajaste con git:**
  ```
  cd $HOME\.claude\memoria
  ```
  ```
  git pull
  ```
  ```
  python -I scripts\instalar.py
  ```
- **Si lo bajaste como ZIP:** baja un ZIP nuevo y reemplaza solo las carpetas `scripts`, `skills`, `tareas-programadas`, `config` e `inicio`, y los archivos `LEEME.md` y `requirements.txt`. No toques `archivo`, `entidades`, `revisiones`, `memoria.db`, `resumen.md`, `rumbo.md`, `decisiones.md` ni `config.json`. Después corre `instalar.py` como en el paso 3.

`instalar.py` mantiene tu nombre, tu memoria y tu configuración. Si la tarea programada cambió, pega el texto nuevo de `tareas-para-crear.txt` en Claude Code para que la reemplace. Si todavía tienes la tarea «Memoria: revisión mensual de estado», pídele a Claude que la borre: ya no se usa, porque la memoria avisa sola al abrir cada sesión.

## Usar
- `/recordar ¿qué decidimos sobre…?`: busca en tus conversaciones. También funciona si preguntas "¿te acuerdas de…?" sin escribir `/recordar`.
- `/anotar <decisión>` o "anota esto": si es una decisión, la agrega al final de `decisiones.md`; si es de un proyecto, la lleva a su página de la wiki; y solo si vale para todo el trabajo (o es un recordatorio), la escribe en el resumen.
- `/entrevista`: arma o pone al día tu rumbo. Conviene repetirla cuando cambien tus metas o cada tres meses (`estado.py` avisa si tiene más de 90 días).
- **Wiki:** no hay comando. Claude lee la página de un proyecto cuando la conversación lo toca, y al cerrar la tarea pone al día su estado actual y agrega una línea al registro (te avisa en una línea). Si aparece un proyecto nuevo, te ofrece crearle página. `/anotar` también escribe en la página que corresponda. Las páginas son markdown: puedes abrirlas y editarlas tú (en `entidades/`, o con Obsidian si quieres verlas enlazadas).
- `/terminado`: Claude lo usa solo en tareas grandes. También puedes escribirlo tú, al empezar ("define los criterios") o al final ("¿quedó todo?").
- Tarea programada "Memoria: sueño semanal" (viernes 16:00): lee el repaso de la semana (`repaso.py --dias 7`), registra en `decisiones.md` las decisiones nuevas, pone al día la wiki, deja la revisión de problemas en `revisiones/revision_AAAA-MM-DD.md` (y una línea en «Recordarle a…» del resumen si encontró algo) y deja el resumen solo con lo general. Corre mientras la app de Claude está abierta. Sus conversaciones, y las de cualquier tarea programada, se guardan aparte: `/recordar` y el repaso las dejan fuera.

Comandos a mano, en PowerShell:
```
python -I $HOME\.claude\memoria\scripts\buscar.py "¿qué decidimos sobre…?"
python -I $HOME\.claude\memoria\scripts\repaso.py --dias 7
python -I $HOME\.claude\memoria\scripts\estado.py
python -I $HOME\.claude\memoria\scripts\estado.py --contar
python -I $HOME\.claude\memoria\scripts\importar_historial.py
```
- `repaso.py` muestra un repaso compacto de un período (`--dias 7`, `--hoy` o `--desde`/`--hasta`), con la línea de cada mensaje para ir al detalle.
- `estado.py --contar` muestra cuántos caracteres tienen el resumen, el rumbo y el índice de la wiki, contra su límite.
- `importar_historial.py` agrega, sin duplicar, conversaciones que hayan quedado fuera (por ejemplo, si los hooks estaban apagados).

**Apagarlo:** quitar los dos hooks de `~/.claude/settings.json` (Stop y SessionStart). Los archivos guardados quedan intactos.

## Qué hay aquí
| Elemento | Para qué |
|---|---|
| `archivo/AAAA-MM/*.md` | Cada conversación, legible. Es la fuente de verdad |
| `resumen.md` | Lo general: reglas para todo el trabajo, recordatorios y pendientes, máx. 2.000 caracteres. Se carga al abrir cada sesión. Lo de cada proyecto va en su página de la wiki |
| `rumbo.md` | Tu misión, metas, proyectos activos, desafíos y forma de trabajar, máx. 1.500 caracteres. Lo arma `/entrevista` y se carga al abrir cada sesión |
| `entidades/` | La wiki: `indice.md` (se carga al abrir cada sesión), una página por proyecto, persona o tema, y `_plantilla.md` con la forma de una página nueva |
| `revisiones/` | Informes de la revisión semanal, con los problemas primero y enlaces a la línea de donde sale cada uno |
| `decisiones.md` | Registro permanente de decisiones. Solo se agregan líneas al final; nunca se borran. `/recordar` lo revisa primero |
| `memoria.db` | Índice de búsqueda. Se puede reconstruir desde `archivo/` |
| `config.json` | Datos de la persona: su nombre, la ruta de Python y desde cuándo hay conversaciones. Lo crea `instalar.py` |
| `config.ejemplo.json` | Ejemplo de `config.json`, para que se vea qué lleva |
| `estado/` | Marcas internas (hasta dónde se leyó cada conversación, última carga, último guardado) y `respaldos/` |
| `errores.log` | Fallos de los scripts. Los hooks nunca bloquean a Claude |
| `modelos/` | Modelo local para buscar por significado (`paraphrase-multilingual-MiniLM-L12-v2`, ~240 MB). Se usa sin conexión |
| `scripts/` | `guardar_turno.py` (hook Stop; aparta las tareas programadas), `cargar_resumen.py` (hook SessionStart: carga resumen, rumbo e índice de la wiki, y avisa si algo falla), `buscar.py` y `significado.py` (búsqueda), `repaso.py` (repaso de un período), `importar_historial.py`, `estado.py` (revisión y conteo), `instalar.py` (instalación), `publicar.py` y `plantillas.py` (subir a GitHub), `comun.py` (piezas compartidas) |
| `skills/` | Plantillas de los comandos `/recordar`, `/anotar`, `/entrevista` y `/terminado`. Los que funcionan quedan en `~/.claude/skills/` |
| `tareas-programadas/` | Plantilla de las instrucciones del sueño semanal. La que funciona queda en `~/.claude/scheduled-tasks/` |
| `inicio/` | Archivos de partida: resumen, registro de decisiones, índice y plantilla de la wiki. `instalar.py` los copia solo si no existen |
| `config/settings-memoria.json` | Plantilla de la parte de `~/.claude/settings.json` que usa la memoria: los hooks y `cleanupPeriodDays` |
| `requirements.txt` | Paquetes de Python que hay que instalar |
| `.gitignore` | Lista de lo que nunca se sube a GitHub |

Solo el código (`scripts/`, las plantillas, `inicio/`, `requirements.txt`, `LEEME.md`, `.gitignore` y `config.ejemplo.json`) está en GitHub. Lo demás es de cada persona y nunca se sube.

Las **plantillas** llevan marcas como `{{NOMBRE}}`, `{{PYTHON}}` y `{{MEMORIA}}` en vez del nombre de la persona y de las rutas de su computador. `instalar.py` cambia las marcas por los datos de cada persona, y `publicar.py` hace lo contrario antes de subir a GitHub. El detalle está en `scripts/plantillas.py`.

## Privacidad
En tu carpeta `memoria` queda todo lo conversado en Claude Code, incluidos datos de colegios o personas si aparecen. No la copies a una carpeta compartida. Haz un respaldo de ella en un lugar personal y no compartido: el repositorio no respalda tus conversaciones.

## Cambiar de computador
Instala igual que arriba. Antes del paso 3, copia desde tu respaldo personal a `$HOME\.claude\memoria` tus carpetas y archivos `archivo`, `entidades`, `revisiones`, `memoria.db`, `resumen.md`, `rumbo.md` y `decisiones.md`. `instalar.py` los respeta y hace todo lo demás. Si no tienes respaldo, la memoria empieza vacía y `instalar.py` ofrece agregar las conversaciones de Claude Code que haya en ese computador.

## Para quien mantiene este repositorio
**Este repositorio es público: cualquiera con el link puede ver lo que se sube.** `.gitignore` deja fuera las conversaciones, el resumen, el rumbo, las decisiones, la wiki, las revisiones, el índice, el modelo, `estado/` y `config.json`, y `publicar.py` quita tu nombre y tus rutas de las plantillas y revisa que no se suba nada personal. Aun así, no escribas datos de personas, colegios ni claves en los scripts ni en las skills.

Para subir un cambio, en PowerShell:
```
python -I $HOME\.claude\memoria\scripts\publicar.py
```
Trae al día las copias de los comandos, la tarea programada y los hooks (con marcas en vez de tu nombre y tus rutas) y muestra qué cambió, sin subir nada. Revisa que no aparezca nada de `archivo/`, `entidades/`, `revisiones/`, `memoria.db`, `estado/`, `modelos/`, `resumen.md`, `rumbo.md`, `decisiones.md` ni `config.json`. Si está bien:
```
python -I $HOME\.claude\memoria\scripts\publicar.py "Qué cambié, en pocas palabras"
```
Antes de subir revisa que no vaya tu nombre, tus rutas, correos ni RUT; si encuentra algo, no sube nada y dice dónde está. Si todo está limpio, guarda el cambio (commit) y lo sube a GitHub (push).
