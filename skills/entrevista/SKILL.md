---
name: entrevista
description: Entrevista a {{NOMBRE}} para armar o poner al día su rumbo (~/.claude/memoria/rumbo.md, máximo 1.500 caracteres), el archivo con su misión, metas, proyectos activos, desafíos y forma de trabajar que Claude lee al abrir cada sesión. Usar con /entrevista, y cuando diga "actualiza mi rumbo", "cambiaron mis metas", "revisemos mis prioridades", "quiero que sepas hacia dónde voy" o similar.
---

# Entrevista de rumbo

El rumbo le dice a Claude **hacia dónde va** {{NOMBRE}}: el resumen guarda lo decidido; el rumbo, lo que se quiere lograr. Claude lo lee al empezar cada sesión, así que tiene que ser corto, concreto y verdadero.

## 1. Ver qué hay

Lee `{{MEMORIA_WIN}}\rumbo.md`.
- **Si no existe:** entrevista completa (paso 2).
- **Si existe:** muéstralo en pocas líneas y pregunta qué cambió. Repasa solo las secciones que {{NOMBRE}} quiera revisar, más las que tengan fechas o metas ya vencidas.

Puedes revisar también `{{MEMORIA_WIN}}\resumen.md` para proponer respuestas ("veo que estás con X, ¿es un proyecto activo?"), pero lo que manda es lo que {{NOMBRE}} diga.

## 2. Preguntar

Haz **dos o tres preguntas por mensaje**, en este orden, con lenguaje simple. Si una respuesta es vaga ("mejorar el programa"), repregunta una vez para hacerla concreta: qué, cuánto, para cuándo.

1. **Misión:** ¿Para qué haces tu trabajo? ¿Qué quieres que cambie gracias a él? ¿Cuál es tu rol y en qué áreas?
2. **Metas (próximos 12 meses):** ¿Qué tres a cinco cosas quieres haber logrado en un año? ¿Cómo sabrías que lo lograste?
3. **Proyectos activos:** ¿En qué estás trabajando ahora? ¿Cuál es el más importante?
4. **Desafíos:** ¿Qué te está frenando o qué te cuesta más?
5. **Cómo trabajar contigo:** ¿Cómo prefieres que te responda Claude (largo, tono, formato)? ¿Qué no quieres que haga?

Si {{NOMBRE}} prefiere saltarse una sección, déjala fuera.

## 3. Redactar

Arma el rumbo con esta forma, en frases cortas y concretas (nada de relleno):

```
# Rumbo · {{NOMBRE}}
Actualizado: AAAA-MM-DD

## Misión
…

## Metas (hasta AAAA-MM)
- … (cómo se mide)

## Proyectos activos
- … (el más importante primero)

## Desafíos
- …

## Cómo trabajar conmigo
- …
```

Muéstraselo completo a {{NOMBRE}} y pregunta si lo guardas o cambias algo. **No guardes sin su visto bueno.**

## 4. Guardar y medir

Si existía un rumbo anterior, guarda primero una copia en `{{MEMORIA_WIN}}\estado\respaldos\rumbo_AAAA-MM-DD.md`. Después escribe `rumbo.md` y cuenta los caracteres:

```
{{PYTHON}} -I {{MEMORIA}}/scripts/largo_resumen.py --rumbo
```

Si pasa de 1.500, acórtalo tú (une puntos, quita palabras) y vuelve a mostrar lo que cambiaste.

## 5. Confirmar

Di en una línea que el rumbo quedó guardado, cuántos caracteres tiene (de 1.500) y que se carga desde la próxima sesión. Sugiere volver a correr /entrevista cuando cambien sus metas, o cada tres meses.

## Reglas

- Solo escribe lo que {{NOMBRE}} dijo o aprobó. No inventes metas.
- No guardes datos personales sensibles de otras personas (RUT, teléfonos, direcciones, salud) ni contraseñas o claves.
- Solo puedes modificar `rumbo.md` y escribir en `estado\respaldos\`.
