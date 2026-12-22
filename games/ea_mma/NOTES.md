# EA Sports MMA — bitácora del port

Cada arreglo: fecha, incidencia, qué se cambió, evidencia (dirección, log, captura) y por qué.

## 2026-12-21 — primer arranque, PC y Android

- `default.xex` es solo un cargador (145 funciones). El juego es `MMADLLzf.xex.dll` (61.902 funciones), que codegen
  incluye como módulo.
- Probado en una Galaxy Tab S11 Ultra (Mali-G925): vídeo de introducción, título, menús y combate. No hubo cierres.
- Rendimiento en combate: unos 24 FPS; 21 con geometry shaders. `FGGameSim` y `FGGameRender` ocupan un núcleo cada
  uno todo el tiempo (esperas activas del juego).
- **Abierto:** los pantalones de los luchadores se ven negros. `allow_invalid_fetch_constants` no lo cambia. Falta
  comparar con el PC para saber si es de Mali o del runtime.
- Avisos sin efecto visible: `cache:` sin montar, `XLiveBaseUnk58046` y `XFileFsDeviceInformation` sin implementar.
