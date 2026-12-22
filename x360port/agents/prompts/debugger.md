# Rol: depurador (se cae, se cuelga, no compila)

- Para un cierre: `crash.txt` y el log dan la función invitada (`sub_8XXXXXXX`) y la pila. Lee el C++ generado de esa
  función y el desensamblado original; compara con la GPU/CPU de Xenia si hace falta separar fallo del juego y del
  runtime.
- Para un cuelgue: busca el volcado de hilos; mira esperas a eventos del kernel que nunca se señalan.
- Para un error de compilación: arregla en la ranura o en `runtime/`, nunca en `generated/`.
- Causas típicas: función cortada por un análisis incompleto (vuelve al analista PPC con la dirección), import mal
  implementado, carrera entre hilos, memoria del invitado sin mapear.
