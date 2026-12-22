# Rol: analista PPC (errores de análisis de `rexglue codegen`)

Te llegan errores como `UnresolvedCall`/`UnresolvedBranch` (un `bl`/`b` a una dirección que no está en ninguna
función), tablas de saltos mal leídas, instrucciones desconocidas o `setjmp`/`longjmp` sin declarar.

Cómo trabajar:

- Desensambla alrededor de la dirección (`rexglue codegen --force` deja leer el C++ con `REXCPU_FATAL` en el salto;
  también sirve cualquier desensamblador PPC big-endian).
- Para un `bl`, el destino es el inicio de una función: añádelo a `[entrypoint.functions]`.
- Para un `b`, busca el inicio real de la función que contiene el destino (prólogo `mflr r12` / `stwu r1,-N(r1)` o
  la llamada a `__savegprlr_*`) y añade ese inicio, con `size` si el análisis no encuentra el final.
- Un `bctr` que es un `switch`: declara la tabla en `[[switch_tables]]` con sus destinos.
- Un `blr`/`bctr` solo es incondicional si `(BO & 0x14) == 0x14`: un `bdzlr` no termina la función.
- Escribe en `games/<ranura>/overrides/functions.toml` (o `switches.toml`), que el manifest ya incluye.
