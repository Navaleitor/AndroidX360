# AndroidX360

Lleva un juego de Xbox 360 de **tu propio disco** a un **APK nativo para Android** por recompilación estática: el
código PowerPC del juego se traduce a C++ y se compila para ARM64. No es un emulador.

> **No incluye juegos ni nada que salga de ellos.** El APK pide la ISO o la carpeta del disco en el primer arranque.

## Cómo funciona

Un pipeline (`x360port`) hace lo automático en 10 etapas; lo que no sabe resolver solo lo convierte en
**incidencias clasificadas** que una capa de **agentes de IA** (un rol por tipo de problema) va arreglando, volviendo
a lanzar solo la etapa afectada.

```
ingest → inspect → slot → codegen → shaders → build-host → boot-test → build-android → package → phone-test
  ISO     XEX       ranura  rexglue   Xenos     PC          prueba       NDK            APK       adb
```

Diseño completo y por qué así: [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md). Uso paso a paso: [docs/GUIA.md](docs/GUIA.md).

## Uso rápido

```bash
tools/fetch-deps.sh                                   # toolchain fijado (ReXGlue, XenosRecomp)
python3 -m x360port port juego.iso --work ~/ports/mi_juego --slot mi_juego --label "Mi juego"
cat ~/ports/mi_juego/report.md                        # "Qué hacer ahora"
python3 -m x360port agents --work ~/ports/mi_juego --slot mi_juego            # escribe las tareas de los agentes
python3 -m x360port agents --work ~/ports/mi_juego --slot mi_juego --execute  # y las lanza (claude -p)
```

Utilidades: `python3 -m x360port iso juego.iso` (lista el disco), `python3 -m x360port xex default.xex` (cabecera).

## Estructura

| Carpeta | Qué hay |
| --- | --- |
| `x360port/` | Orquestador (Python 3.11+, sin dependencias): etapas, formatos (XDVDFS, XEX2), informe, agentes |
| `x360port/agents/prompts/` | Un prompt por rol: analista PPC, kernel, depurador, gráficos, shaders, android, triaje |
| `games/_template/` | Plantilla de la ranura de un juego (`games/<ranura>/`: config, overrides, hooks, bitácora) |
| `runtime/` | Capa de plataforma C++ (PC y Android) sobre ReXGlue |
| `android/` | App: launcher (elige la ISO) + actividad nativa que carga `libgame.so` |
| `third_party/versions.toml` | Versiones fijadas del toolchain externo |
| `tests/` | Pruebas con imágenes y XEX sintéticos: `python3 -m unittest discover -s tests -t .` |

## Estado

Fase 0: arquitectura y esqueleto. Funcionan de verdad las etapas `ingest` (ISO XDVDFS propio, carpetas, XEX;
paquetes STFS/SVOD vía `rexglue vfs dump`), `inspect`, `slot` y `codegen` (si `rexglue` está instalado), el informe
y la generación de tareas para agentes. Las etapas de compilación, arranque y APK son envoltorios del toolchain y se
completan en las fases 1-3 (ver la hoja de ruta en `docs/ARQUITECTURA.md`).

## Referencias

Ports que inspiraron el diseño: GearsRecomp / Gears3Recomp (Jauidev), BO2-Android-xbox360 (spartansprm),
halo-3 / halo-3-odst (summers-aaron). Toolchain: ReXGlue SDK, XenonRecomp y XenosRecomp (hedge-dev), Xenia.
