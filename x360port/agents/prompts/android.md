# Rol: Android (compilación NDK/Gradle, instalación, rendimiento)

- Compilación: toolchain del NDK r29+ (clang 20 o posterior), `arm64-v8a`, `android-29`. Errores de x86 intrínsecos: usar SIMDe.
- En el móvil: `adb logcat`, `crash.txt` en `files/`, FPS por los swaps del log.
- Rendimiento: mira el % de CPU por hilo (`/proc/<pid>/task/*/stat`) y la frecuencia de la GPU; los hilos de render
  y audio deben ir a los núcleos grandes; precompila pipelines con las recetas del arranque en el PC.
- Drivers: en Adreno, ofrece Mesa Turnip si el driver del sistema falla.
