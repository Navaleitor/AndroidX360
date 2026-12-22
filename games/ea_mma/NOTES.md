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

## 2026-12-21 y 22 — rendimiento y audio

Cifras y método en [docs/PLAN_RENDIMIENTO.md](../../docs/PLAN_RENDIMIENTO.md).

- Combate a 30 FPS fijos (`fps_limit = 30`); 10 minutos seguidos con la superficie en 37,3 °C como máximo y sin
  recorte térmico. Sin límite, ~37 FPS; con sombreado 2x2 y salida de 1280, 42–43.
- **60 FPS no se alcanzan** con la GPU emulada: ni recortando el dibujo a la mitad por lado (~53).
- La app tiene menú de gráficos: sombreado, salida a la pantalla, filtrado y límite de FPS.
- Apagar las sombras saltando el dibujo de solo profundidad (`gpu.vulkan.skip_depth_only_max_pitch`) no dio FPS ni
  las quitó de forma clara. El ajuste queda en el motor, apagado y fuera del menú.
- **Abierto:** el audio suena entrecortado. El juego entrega en silencio un 35 % de los bloques; sospecha, sin
  comprobar, en la decodificación XMA.
