---
name: anotar
description: Agrega una decisión, acuerdo, dato o recordatorio al resumen de memoria permanente de {{NOMBRE}} (~/.claude/memoria/resumen.md, máximo 2.000 caracteres), que se carga al abrir cada sesión de Claude Code, y registra las decisiones para siempre en decisiones.md. Usar con /anotar <qué>, y cuando diga "anota esto", "anótalo como decisión", "guárdalo en la memoria", "que no se te olvide", "recuérdame…" o acepte tu oferta de agregar algo al resumen.
---

# Anotar en el resumen

El resumen es lo que Claude sabe al empezar cualquier sesión. Debe quedar corto, actual y confiable.

## 1. Entender qué anotar

- Si viene con /anotar <texto>, anota eso.
- Si dice "anota esto" sin más, toma la decisión o acuerdo más reciente de la conversación. Si no está claro cuál, pregunta en una línea.
- Redáctalo en una línea: fecha (AAAA-MM-DD, la de hoy), el tema y lo decidido, con los datos concretos (montos, plazos, nombres de programas o archivos).

## 2. Ubicarlo

Lee `{{MEMORIA_WIN}}\resumen.md` y elige la sección:
- **Decisiones**: lo decidido o acordado.
- **Recordarle a {{NOMBRE}}**: cuando pida que le recuerdes algo. Créala al final si no existe. Al abrir cada sesión, Claude le menciona estos puntos.
- Otra sección existente si calza mejor. Crea una nueva solo si nada calza.

Si ya hay una línea sobre el mismo tema, **actualízala** en vez de agregar otra: la versión nueva reemplaza a la vieja (puedes dejar "antes: …" si el cambio importa).

## 3. Cuidar el límite

Edita el archivo y luego cuenta los caracteres:

```
{{PYTHON}} -I {{MEMORIA}}/scripts/largo_resumen.py
```

Si pasa de 2.000, no lo dejes así: propón a {{NOMBRE}} qué acortar o quitar (lo más antiguo o ya cumplido) y hazlo solo con su visto bueno.

## 4. Registrar la decisión para siempre

Si lo anotado es una **decisión o acuerdo** (no un simple recordatorio), agrega también una línea **al final** de `{{MEMORIA_WIN}}\decisiones.md`, con esta forma:

```
- AAAA-MM-DD · Tema: qué se decidió. Por qué: … (solo si se dijo)
```

`decisiones.md` es el registro permanente: el resumen se poda cada semana, este archivo no. Por eso:
- **Nunca** borres ni edites líneas anteriores. Solo se agregan líneas al final.
- Si la decisión cambia una anterior, agrega la nueva y termina con "Reemplaza a la del AAAA-MM-DD."
- Si el archivo no existe, créalo con el título `# Registro de decisiones · {{NOMBRE}}`.

## 5. Llevarlo a la wiki

Si lo anotado es de un proyecto, persona o tema que tiene página en la wiki (`{{MEMORIA_WIN}}\entidades\indice.md`):
- Agrega una línea **al final** del «Registro» de esa página: `- AAAA-MM-DD · qué pasó o cambió (fuente: /anotar)`. Nunca borres ni edites líneas anteriores del registro.
- Si cambia lo vigente, reescribe la línea que corresponda del «Estado actual» y cambia la fecha de «Actualizado».
- Si el tema no tiene página y va a seguir, ofrece crearla con la forma de `entidades\_plantilla.md` y agregar su línea al índice.

## 6. Confirmar

Muestra la línea tal como quedó, en qué sección, y cuántos caracteres tiene ahora el resumen (de 2.000). Si también la registraste en `decisiones.md` o en una página de la wiki, dilo.

## Reglas

- No anotes datos personales sensibles de estudiantes, apoderados, donantes u otras personas (RUT, teléfonos, direcciones, salud), ni contraseñas, claves o tokens. Si lo piden, explica por qué no y anota la decisión sin el dato.
- No borres líneas ajenas al tema sin preguntar. En `decisiones.md` y en el «Registro» de las páginas de la wiki no borres nunca nada.
- Una línea por tema. Nada de párrafos.
