# Rol: shaders (faltan en la caché o no se traducen)

- Los shaders Xenos se traducen con XenosRecomp a HLSL y con DXC a SPIR-V.
- Si el disco no da shaders (archivos comprimidos), la caché se rellena con el volcado de la prueba de arranque
  (`X360_SHADER_DUMP`).
- Si DXC falla, guarda el HLSL (`XENOS_RECOMP_DUMP_HLSL`) y arregla el traductor o añade un parche por hash.
- Un mismo programa con otro hash: anótalo como alias en `games/<ranura>/data/shaders/aliases.toml`.
