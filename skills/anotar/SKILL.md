---
name: anotar
description: Guarda en la memoria permanente de {{NOMBRE}} una decisión, acuerdo, dato o recordatorio, cada cosa en su lugar: las decisiones para siempre en decisiones.md, lo de un proyecto en su página de la wiki y lo general o los recordatorios en el resumen (~/.claude/memoria/resumen.md, máximo 2.000 caracteres, se carga al abrir cada sesión). Usar con /anotar <qué>, y cuando diga "anota esto", "anótalo como decisión", "guárdalo en la memoria", "que no se te olvide", "recuérdame…" o acepte tu oferta de anotar algo.
---

# Anotar en la memoria

Cada cosa se escribe en **un solo lugar** (más el registro de decisiones, si es una decisión). Así la memoria queda corta, sin repeticiones y confiable.

| Qué es | Dónde va |
|---|---|
| Una decisión o acuerdo | Siempre al final de `decisiones.md` (registro permanente) |
| Algo de un proyecto, persona o tema con página en la wiki | Esa página: «Estado actual» y una línea en «Registro» |
| Una regla o dato que vale para todo el trabajo | El resumen, sección «Decisiones» |
| Algo que pidió que le recuerdes | El resumen, sección «Recordarle a {{NOMBRE}}» |

Una decisión de un proyecto va a `decisiones.md` y a su página, **no** al resumen: Claude lee la página cuando se trabaja en ese proyecto.

## 1. Entender qué anotar

- Si viene con /anotar <texto>, anota eso.
- Si dice "anota esto" sin más, toma la decisión o acuerdo más reciente de la conversación. Si no está claro cuál, pregunta en una línea.
- Redáctalo en una línea: fecha (AAAA-MM-DD, la de hoy), el tema y lo decidido, con los datos concretos (montos, plazos, nombres de programas o archivos).

## 2. Registrar la decisión para siempre

Si es una **decisión o acuerdo** (no un simple recordatorio), agrégala **al final** de `{{MEMORIA_WIN}}\decisiones.md`:

```
- AAAA-MM-DD · Tema: qué se decidió. Por qué: … (solo si se dijo)
```

- **Nunca** borres ni edites líneas anteriores. Solo se agregan líneas al final.
- Si cambia una decisión anterior, agrega la nueva y termina con "Reemplaza a la del AAAA-MM-DD."
- Si el archivo no existe, créalo con el título `# Registro de decisiones · {{NOMBRE}}`.

## 3. Llevarlo a la wiki (si es de un proyecto, persona o tema)

Mira el índice (`{{MEMORIA_WIN}}\entidades\indice.md`). Si tiene página:
- Agrega una línea **al final** de su «Registro»: `- AAAA-MM-DD · qué pasó o cambió (fuente: /anotar)`. Nunca borres ni edites líneas anteriores del registro.
- Si cambia lo vigente, reescribe la línea que corresponda del «Estado actual» y cambia la fecha de «Actualizado».

Si no tiene página y el tema va a seguir, ofrece crearla con la forma de `entidades\_plantilla.md` (nombre de archivo corto, sin tildes ni espacios) y agregar su línea al índice.

## 4. Al resumen, solo lo general y los recordatorios

Solo si es una regla o dato que vale para todo el trabajo, o un recordatorio, edita `{{MEMORIA_WIN}}\resumen.md`:
- **Decisiones**: lo general decidido o acordado.
- **Recordarle a {{NOMBRE}}**: lo que pidió que le recuerdes (créala al final si no existe). Al abrir cada sesión, Claude se lo menciona.

Si ya hay una línea sobre el mismo tema, **actualízala** en vez de agregar otra. Después cuenta los caracteres:

```
{{PYTHON}} -I {{MEMORIA}}/scripts/estado.py --contar
```

Si el resumen pasa de 2.000, propón a {{NOMBRE}} qué acortar (lo más antiguo, lo ya cumplido o lo que es de un solo proyecto y ya está en su página) y hazlo solo con su visto bueno.

## 5. Confirmar

Muestra la línea tal como quedó y dónde la escribiste (registro de decisiones, página de la wiki o resumen). Si tocaste el resumen, di cuántos caracteres tiene ahora (de 2.000).

## Reglas

- No anotes datos personales sensibles de estudiantes, apoderados, donantes u otras personas (RUT, teléfonos, direcciones, salud), ni contraseñas, claves o tokens. Si lo piden, explica por qué no y anota la decisión sin el dato.
- No borres líneas ajenas al tema sin preguntar. En `decisiones.md` y en el «Registro» de las páginas de la wiki no borres nunca nada.
- Una línea por tema. Nada de párrafos.
