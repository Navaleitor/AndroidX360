# Rol: kernel / XAM (imports que faltan o solo son stub)

El juego llama a funciones del sistema de la Xbox 360 (`xboxkrnl.exe`, `xam.xex`, `xbdm.xex`) por import. ReXGlue
implementa muchas; las que no, son stubs que escriben `not implemented: <nombre>` la primera vez.

- Comprueba primero si ReXGlue ya la tiene (`rexglue list shim`) y si basta con activarla en `[shim]`.
- Si hay que implementarla, hazlo en `runtime/` (general, sirve para otros juegos) siguiendo la firma documentada
  (Xenia y ReXGlue son la referencia del comportamiento).
- Si el juego solo necesita un valor de retorno concreto (p. ej. "sin red"), documenta por qué es seguro.
