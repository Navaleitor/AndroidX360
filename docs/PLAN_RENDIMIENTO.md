# Rendimiento (EA Sports MMA, Dimensity 9400+ / Mali-G925)

Mediciones del 2026-12-21, en la escena de combate.

## Resultado

| | Antes | Ahora |
|---|---|---|
| FPS en combate | ~24, variables | 30 fijos (limitados) |
| Sin límite | ~24 | 35–38 |
| Hilo `FGGameRender` | ~un núcleo entero | ~23 % |
| Hilo `FGGameSim` | un núcleo entero | ~31 % |

## Qué se hizo

- **Subidas de memoria al inicio del envío** (`gpu.vulkan.hoist_shared_memory_uploads`): eran el 80 % de los cortes de
  pasada. De ~25 a ~37 FPS.
- **Límite de cuadros** (`gpu.vulkan.swap_limit`, `fps_limit` en `game.toml`): 30. Bajar el vblank no sirve: las pantallas
  que el juego dibuja cada dos pulsos caen a 15.
- **Esperas activas:** los `db16cyc` del juego y `NtYieldExecution` (solo Android) ceden el núcleo o duermen.
- **Tasa de sombreado** (`gpu.vulkan.shading_rate`, apagada): 2x2 en la geometría que escribe profundidad da ~41 FPS
  sin límite (+13 %), con la imagen algo pixelada.

## Segunda ronda (2026-12-22), sin límite

| Cambio | FPS |
|---|---|
| Base | ~35 |
| Área de pasada ajustada a lo dibujado (`gpu.vulkan.fit_render_area`, activada) | ~37,5 |
| Lo anterior, salida de 1280 de ancho y sombreado 2x2 | 42–43,5 |

- La salida a la pantalla (`--app_output_width`, menú de la app) por sí sola quedó dentro del margen de ruido.
- Apagar las sombras (`gpu.vulkan.skip_depth_only_max_pitch=640`) no dio FPS y no se vio claro que las quite.
- 1440p: 16–17 FPS, fuera del menú.

**Audio, pendiente:** el juego entrega vacíos (todo ceros) el 35 % de los bloques que manda (19.872 medidos, ninguno
con NaN ni infinitos, pico máximo 1). En combate el patrón es regular, 2 con sonido y 2 en silencio (512 muestras, el
tamaño de un bloque XMA). El mezclador casi nunca se queda sin bloque, así que el fallo está antes: en lo que el juego
mezcla, probablemente con lo que le da el decodificador XMA (`src/kernel/xma/context.cpp`), sin comprobar. No depende
de los FPS: pasa igual a 30 y sin límite.

### Dibujar por debajo de 720p: descartado

Techo medido recortando el dibujo (sin el coste de reescalar), sin límite: 100 % por lado ~37 FPS, 75 % (960x540)
~42, 50 % (640x360) ~53. No llega a 60 y exige rehacer la emulación de EDRAM.

### Holgura a 30 FPS

Carga de GPU (reloj por ocupación, % del máximo), media de 10 muestras: 84 % de fábrica; 62 % con sombreado 2x2 y
salida de 1280. En ambos, 30 FPS fijos.

## 60 FPS

No se alcanzan con el renderer actual. Sin apenas píxeles (recorte 1x1) el combate llega a 60, así que ni la CPU ni el
juego lo impiden. Se estima que de ~27 ms de GPU por cuadro, ~12 no dependen de los píxeles y ~15 sí: para bajar de
16,7 ms habría que quitar unas tres cuartas partes del coste de píxeles. Decirle al juego que la pantalla es de 640x480
no cambia nada.

Caminos que quedan, todos grandes y sin garantía:

1. Dibujar por debajo de 720p dentro de la emulación de EDRAM (hoy la escala solo admite 1x o más).
2. Un renderer nativo para el juego, sin emular la GPU.

## Qué hacen otros proyectos

Ninguno publica mejoras medidas en Mali ni control de temperatura. Varios son GPL: se toman ideas, no código.

- `vaduur/LibertyRecompAndroid`: límite de 30 FPS, menos espera activa, `-march=armv8.2-a`, ThinLTO y PGO.
- `Jauidev/GearsRecomp`: 30 FPS en un Mali-G615 con renderer nativo.
- `Gabrick75/fh2-recompiled`: límite de FPS y espera con futex.
- `naubasurq/rexglue-sdk-android`: requisitos relajados para Mali, núcleos grandes opcionales.
