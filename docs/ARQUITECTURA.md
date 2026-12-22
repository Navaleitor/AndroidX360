# Arquitectura de AndroidX360

AndroidX360 lleva un juego de Xbox 360 desde su disco (ISO, carpeta extraída o `default.xex`) hasta un APK que
corre el código del juego **nativo en ARM64**. No es un emulador: el código PowerPC se traduce a C++ antes de
compilar (recompilación estática) y solo se emula lo que no se puede traducir (el procesador de comandos de la GPU,
el audio XMA y el kernel del sistema).

## 1. ¿Es viable "le paso la ISO y me da un APK"?

Sí, **en parte**. Lo que dicen las repos de referencia:

| Repo | Técnica | Qué nos enseña |
| --- | --- | --- |
| `Jauidev/GearsRecomp`, `Jauidev/Gears3Recomp` | Recompilación estática (XenonRecomp/ReXGlue) + renderer nativo Vulkan, con una herramienta (`port.py`) que va del disco al APK en 7 pasos | El flujo automático existe y funciona, **pero** cada juego nuevo aún deja trabajo "a mano": funciones D3D no encontradas, imports que solo son stub, instrucciones o saltos sin resolver, fallos de imagen propios del motor |
| `spartansprm/BO2-Android-xbox360` | Recompilación estática sobre ReXGlue SDK + XenosRecomp, con mucho código propio del juego (`gaps.toml`, `overrides.toml`) | Un juego grande necesita muchos parches por juego; la base (ReXGlue) es reutilizable |
| `summers-aaron/halo-3`, `halo-3-odst` | **Decompilación** a C++ legible (byte a byte) + SDK de reemplazo | Máxima calidad, pero meses de trabajo humano por juego: **no se puede automatizar**; solo sirve como referencia del runtime y del empaquetado |

Conclusión: la parte mecánica (extraer, recompilar, generar el proyecto, compilar, empaquetar, probar) se puede
automatizar al 100 %. El "último tramo" de cada juego (lo que el análisis no resuelve solo) no se puede resolver con
reglas fijas. Por eso el diseño es **híbrido**:

1. Un **pipeline determinista** (`x360port`) que hace todo lo automatizable y, cuando algo falla, no se para con un
   error opaco: genera **incidencias clasificadas** (`report.json`) con el archivo, la dirección y la evidencia.
2. Una **capa de agentes de IA** que toma cada incidencia, la asigna a un agente especialista con su propio prompt y
   sus límites, y vuelve a lanzar solo la etapa afectada hasta que el informe queda limpio o se acaba el presupuesto.

Con un juego "fácil" (mismo XDK que uno ya portado, motor conocido) el pipeline puede acabar solo. Con uno nuevo,
los agentes hacen el trabajo que en GearsRecomp está marcado como "(a mano)".

## 2. Piezas

```
           ISO / carpeta / XEX
                    │
   ┌────────────────▼─────────────────┐
   │ x360port (orquestador, Python)   │  etapas 1-9, report.json, report.md
   └───┬──────────────┬───────────────┘
       │ usa          │ incidencias
       ▼              ▼
 ┌───────────┐  ┌─────────────────────────┐
 │ Toolchain │  │ Agentes (x360port.agents)│  analista, kernel, gráficos,
 │ externo   │  │  - un prompt por rol     │  shaders, android/rendimiento
 └───────────┘  │  - claude -p (headless)  │
   ReXGlue SDK  └─────────────────────────┘
   XenosRecomp
   DXC, NDK, Gradle
       │
       ▼
 games/<ranura>/   ← lo propio de cada juego (manifest, hooks, parches, shaders)
 runtime/          ← capa de plataforma Android (Vulkan, audio, input, archivos)
 android/          ← app: launcher (elige la ISO) + actividad nativa del juego
       │
       ▼
   xport-<ranura>.apk
```

### 2.1 Toolchain externo (no se reescribe)

| Componente | Para qué | Licencia |
| --- | --- | --- |
| [ReXGlue SDK](https://github.com/rexglue/rexglue-sdk) | `rexglue codegen`: XEX → C++ (análisis de funciones, tablas de saltos, vtables, SEH); runtime de kernel/XAM; procesamiento de la GPU (de Xenia) | BSD-3 |
| [XenosRecomp](https://github.com/hedge-dev/XenosRecomp) | Shaders Xenos → HLSL | MIT |
| DXC | HLSL → SPIR-V | NCSA/MIT |
| Android NDK r29+, SDK, Gradle | Compilar a ARM64 y empaquetar | — |

Se fijan por versión en `third_party/versions.toml` y se descargan con `tools/fetch-deps.sh`; no se copian al repo.
ReXGlue todavía no tiene preset de Android (sí `linux-arm64`): la capa `runtime/` y el toolchain de CMake de
Android son lo que añadimos nosotros, como hacen BO2 y Gears.

> Licencias: si se usa código GPL-3 (p. ej. el renderer xnative de Liberty Recompiled que usa Gears), todo el APK
> pasa a ser GPL-3. El diseño base usa solo piezas BSD/MIT; el renderer nativo es un módulo opcional.

### 2.2 Ranura de juego `games/<ranura>/`

Todo lo propio de un juego vive en su ranura, y el resto del repo no sabe nada de juegos concretos:

| Archivo | Quién lo escribe | Qué es |
| --- | --- | --- |
| `game.toml` | etapa `slot` | título, Title ID, XEX aceptados, nombre del APK (`com.androidx360.<ranura>`) |
| `<ranura>_manifest.toml` | etapa `codegen`, luego agentes | manifest de ReXGlue: funciones, tablas de saltos, `longjmp`, hooks |
| `overrides/*.toml` | agentes | lo encontrado a mano/por agentes; gana a la detección automática |
| `src/hooks.cpp` | agentes | hooks y parches del juego |
| `data/shaders/` | etapa `shaders` | caché de shaders traducidos |
| `NOTES.md` | agentes | bitácora: qué se probó, qué se arregló y por qué |

El código generado (`generated/`) y los datos del juego **nunca** se suben al repo.

## 3. Etapas del pipeline

Cada etapa es idempotente, escribe su log en `<trabajo>/logs/<etapa>.log` y devuelve un `StageResult`
(`ok` / `needs_work` / `failed` + incidencias). El orquestador para en la primera etapa que no está `ok` salvo con
`--keep-going`, y `--from <etapa>` vuelve a empezar ahí (lo que usan los agentes tras un arreglo).

| # | Etapa | Entrada → salida | Automatizable |
| --- | --- | --- | --- |
| 1 | `ingest` | ISO/carpeta/XEX → `<trabajo>/disc/` | Sí (XDVDFS propio; STFS/SVOD vía `rexglue vfs dump`) |
| 2 | `inspect` | `default.xex` → `xex.json` (Title ID, base, entry, imports, compresión/cifrado) | Sí |
| 3 | `slot` | → `games/<ranura>/` desde la plantilla | Sí |
| 4 | `codegen` | XEX → manifest + `rexglue codegen` → C++ | Sí; errores de análisis → incidencias `codegen.*` |
| 5 | `shaders` | disco/volcado → caché de shaders | Sí; shaders comprimidos necesitan el volcado del arranque |
| 6 | `build-host` | → ejecutable Linux/Windows | Sí; errores de compilación/enlace → incidencias `build.*` |
| 7 | `boot-test` | arranque en el PC, capturas, clasifica (en marcha / colgado / se cae / negro) | Sí; resultado → incidencias `runtime.*` / `gpu.*` |
| 8 | `build-android` | NDK + CMake → `libmain.so` + módulos (arm64-v8a) | Sí |
| 9 | `package` | Gradle → APK firmado | Sí |
| 10 | `phone-test` (opcional) | adb: instala, arranca, logcat, FPS | Sí, con un móvil conectado |

Probar primero en el PC (etapas 6-7) es deliberado: arrancar, depurar y capturar en el PC es mucho más rápido que
en el móvil, y el mismo C++ generado compila para x64 y ARM64.

## 4. Incidencias y agentes

Cada incidencia tiene `kind`, `stage`, `severity`, `summary`, `evidence` (líneas de log, direcciones) y `files`.
El `kind` decide el agente:

| `kind` | Agente | Ejemplos |
| --- | --- | --- |
| `codegen.branch_unresolved`, `codegen.jump_table`, `codegen.unknown_instruction`, `codegen.setjmp` | **analista PPC** | salto a una dirección sin función, `switch` partido, `longjmp` sin declarar |
| `build.missing_import`, `runtime.stub_called` | **kernel/XAM** | import que solo es stub y el juego necesita |
| `runtime.crash`, `runtime.hang` | **depurador** | excepción en `sub_8xxxxxxx`, bloqueo |
| `gpu.black_frames`, `gpu.draw_rejected`, `gpu.d3d_not_found` | **gráficos** | capturas negras, funciones D3D no localizadas |
| `shaders.missing`, `shaders.translate_failed` | **shaders** | shader sin traducir, error de DXC |
| `android.build`, `android.perf` | **android/rendimiento** | NDK, Gradle, FPS bajos, hilos |

El flujo (`x360port agents run`):

```
loop hasta report limpio o presupuesto agotado:
    report = pipeline(from=etapa_más_temprana_con_incidencias)
    para cada incidencia abierta (por prioridad: bloquea compilar > bloquea arrancar > imagen > rendimiento):
        agente = rol(incidencia.kind)
        tarea  = prompt del rol + incidencia + rutas permitidas
        claude -p <tarea> (solo puede tocar games/<ranura>/ y su worktree)
        el agente deja: parche + entrada en NOTES.md + "qué etapa repetir"
```

Reglas de los agentes (en sus prompts):

- Solo escriben en `games/<ranura>/` (y, el agente de runtime, en `runtime/`); nunca en el código generado.
- Cada arreglo va con evidencia (dirección, log, captura) en `NOTES.md`.
- No se "arregla" un fallo desactivando la comprobación que lo detecta.
- Si no pueden, cierran la incidencia como `blocked` con lo que falta, para que lo vea una persona.

## 5. App Android

- **Launcher** (Kotlin): elige la ISO o la carpeta con el selector del sistema (SAF), comprueba el Title ID contra
  `game.toml`, copia la ISO a `files/game.iso` (se monta sin extraer), opciones (resolución, driver Turnip en Adreno), último error.
- **Actividad del juego** (`GameActivity`, sobre `SDLActivity`): carga `libmain.so`, crea la superficie Vulkan,
  entrada táctil y mandos.
- Requisitos: arm64-v8a, Android 10+, Vulkan 1.1+.
- El APK **no lleva datos del juego**: el usuario elige su propia copia en el primer arranque.

## 6. Hoja de ruta

1. **Fase 0 (este PR):** arquitectura, orquestador con etapas 1-4 funcionando (ISO, XEX, manifest, ranura),
   etapas 5-10 como envoltorios del toolchain, capa de agentes con prompts por rol, esqueleto de runtime y app.
2. **Fase 1:** compilar ReXGlue para Android (toolchain NDK) y arrancar un homebrew/XEX pequeño en el móvil.
3. **Fase 2:** primer juego real de punta a punta en el PC (etapas 1-7) con la capa de agentes.
4. **Fase 3:** APK de ese juego, pruebas en el móvil y rendimiento.
5. **Fase 4:** segundo juego con otro motor/XDK para medir cuánto queda "a mano".
