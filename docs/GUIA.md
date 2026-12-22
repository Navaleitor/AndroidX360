# Guía: portar un juego con x360port

## 0. Requisitos

- Python 3.11+.
- ReXGlue SDK compilado e instalado (`tools/fetch-deps.sh` lo descarga; compilar según https://docs.rexglue.com).
  Exporta `X360_REXGLUE=<install>/bin/rexglue`.
- Para shaders: XenosRecomp (`X360_XENOSRECOMP`) y DXC.
- Para el APK: Android SDK 35, NDK 29.0.14206865 (`ANDROID_NDK_HOME`), JDK 17.
  ReXGlue no publica binarios para Android: `build-android` compila sus fuentes (`third_party/src/rexglue-sdk`) con
  nuestro parche `third_party/patches/rexglue-sdk.patch`, que `tools/fetch-deps.sh` aplica.
- En Windows, además: LLVM/Clang 22 o posterior y las herramientas de C++ de Visual Studio; exporta `PYTHONUTF8=1`.
- Tu copia del juego: ISO, carpeta del disco extraído o `default.xex`.

## 1. Lanzar el pipeline

    python3 -m x360port port <juego> --work <carpeta> --slot <ranura> [--label "Nombre"]
        [--from ETAPA] [--to ETAPA] [--keep-going] [--seconds 300] [--phone] [--dry-run]

- `<ranura>`: minúsculas, cifras y `_`. Es `games/<ranura>/` y el paquete `com.androidx360.<ranura>`.
- La carpeta de trabajo va **fuera del repo**: ahí quedan el disco extraído, el proyecto de ReXGlue, el código
  generado, los logs (`logs/<etapa>.log`), `state.json`, `xex.json`, `report.json` y `report.md`.
- `--from` repite desde una etapa (lo que hacen los agentes tras un arreglo). `--dry-run` escribe en los logs los
  comandos externos sin ejecutarlos: sirve para revisar el flujo sin toolchain.

### En el móvil

La app pide la ISO y la copia, o se puede copiar por cable, y `--from phone-test --phone` la prueba y deja capturas y
logs en `<carpeta>/phone/`:

    adb push <juego.iso> /sdcard/Android/data/com.androidx360.<ranura>/files/game.iso

Opciones extra del runtime, una por línea, en `files/args.txt` (por ejemplo `--hid.mnk_mode=true` para jugar con
teclado). Para perfilar: `simpleperf record --app com.androidx360.<ranura> -g`.

## 2. Leer el informe

`report.md` empieza por **Qué hacer ahora**: las incidencias abiertas, de la que más bloquea a la que menos
(no compila → no arranca → imagen → rendimiento). Cada una tiene un `kind` que decide qué agente la trata y un `id`
estable entre ejecuciones.

## 3. Agentes

    python3 -m x360port agents --work <carpeta> --slot <ranura>             # escribe <carpeta>/agent-tasks/*.md
    python3 -m x360port agents --work <carpeta> --slot <ranura> --execute   # y lanza cada tarea

Con `--execute` cada tarea se manda a Claude Code en modo no interactivo (`claude -p`, modelo `claude-opus-5-5`
por defecto; cámbialo con `X360_AGENT_MODEL`, o pon otro comando en `X360_AGENT_CMD`, que recibe la tarea por la
entrada estándar). El agente solo puede tocar las rutas de su rol, deja el porqué en `games/<ranura>/NOTES.md` y
termina con `RESULT: fixed | blocked <motivo> | retry <qué falta>`. El bucle repite desde la etapa más temprana
que se tocó, hasta que no quedan incidencias, todas están `blocked` o se llega a `--rounds`.

Sin `--execute` las tareas quedan escritas para trabajarlas a mano o con cualquier otro agente.

## 4. Qué va en la ranura

| Archivo | Para qué |
| --- | --- |
| `game.toml` | Título, Title ID, XEX aceptados, paquete, opciones de runtime |
| `overrides/*.toml` | Lo que el análisis no encontró (funciones, tablas de saltos, D3D). El manifest los incluye todos |
| `src/*.cpp` | Hooks y parches del juego (también los lee `rexglue codegen` para los mid-function hooks) |
| `data/shaders/` | Caché de shaders (el contenido generado no se sube) |
| `NOTES.md` | Bitácora de arreglos con evidencia |
