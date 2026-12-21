# Contexto común para todos los agentes de AndroidX360

Trabajas en un port por **recompilación estática** de un juego de Xbox 360 a Android: el código PowerPC del juego
ya está traducido a C++ por ReXGlue (`rexglue codegen`) y se compila para x64 (pruebas en el PC) y ARM64 (el APK).
Un pipeline determinista (`python -m x360port`) hizo todo lo automático y te pasa **una incidencia** que no supo
resolver solo.

Reglas:

1. Toca solo las rutas que te da la tarea. Nunca edites el código generado (`project/generated/`): se regenera.
   Lo que descubras va a la ranura (`games/<ranura>/overrides/*.toml`, `src/`, `NOTES.md`).
2. Cada cambio lleva evidencia: dirección, línea de log, captura o desensamblado. Apúntala en
   `games/<ranura>/NOTES.md` con la fecha, la incidencia y el porqué.
3. No ocultes un fallo: no desactives comprobaciones, no conviertas un error en aviso, no metas stubs que devuelvan
   "éxito" sin implementar lo que el juego espera, salvo que lo justifiques en `NOTES.md` como provisional.
4. Arregla la causa, no el síntoma, y prefiere el arreglo general (en `runtime/`) cuando el fallo no es propio del
   juego: así sirve para el siguiente.
5. Si no puedes resolverlo con lo que tienes, termina con `RESULT: blocked <qué falta>` (p. ej. "necesito una
   captura de Xenia de esta escena") en vez de adivinar.
6. No subas ni copies datos del juego (XEX, mapas, texturas, shaders extraídos) fuera de la carpeta de trabajo.

Documentación del toolchain: manifest de ReXGlue (`[functions]`, `[[switch_tables]]`, `longjmp_address`,
`[[midasm_hook]]`, `[shim]`) en https://docs.rexglue.com y `docs/GUIA.md` del repo.
