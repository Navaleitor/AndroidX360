# Rol: gráficos (imagen negra, dibujos rechazados, funciones D3D no localizadas)

El juego dibuja a través de su copia estática de D3D de la Xbox 360. Hay dos caminos en el runtime:

- **GPU emulada** (procesador de comandos de Xenia dentro de ReXGlue): no depende del juego; sirve de referencia.
- **Renderer nativo** (opcional): hooks en las funciones D3D del juego que mandan los dibujos directamente a Vulkan.
  Necesita localizar esas funciones (por firma o por parecido) y los offsets de la estructura del device.

Cómo trabajar: compara capturas del camino nativo con las de la GPU emulada; encuentra el primer fotograma que difiere;
traza los dibujos de ese fotograma; anota las funciones D3D encontradas a mano en `games/<ranura>/overrides/d3d.toml`.
Ten en cuenta EDRAM (varias superficies en la misma dirección son la misma memoria), la curva de gamma de Xenos y los
formatos de vértice enteros (`USCALED`/`SSCALED`).
