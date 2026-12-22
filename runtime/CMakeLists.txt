# Runtime de AndroidX360: une el C++ generado por rexglue con la capa de plataforma.
# Lo incluye el proyecto de cada port (x360port escribe <trabajo>/project); X360_SLOT_DIR apunta a games/<ranura>.
cmake_minimum_required(VERSION 3.25)

set(X360_RUNTIME_DIR ${CMAKE_CURRENT_LIST_DIR})

add_library(x360_platform STATIC
  ${X360_RUNTIME_DIR}/src/platform.cpp
)
target_include_directories(x360_platform PUBLIC ${X360_RUNTIME_DIR}/include)
target_compile_features(x360_platform PUBLIC cxx_std_23)

if(ANDROID)
  # El juego en Android es una librería compartida que carga la actividad nativa.
  target_sources(x360_platform PRIVATE ${X360_RUNTIME_DIR}/src/android/android_main.cpp)
  target_link_libraries(x360_platform PUBLIC android log)
  set(X360_GAME_TARGET_TYPE SHARED)
else()
  target_sources(x360_platform PRIVATE ${X360_RUNTIME_DIR}/src/host_main.cpp)
  set(X360_GAME_TARGET_TYPE EXECUTABLE)
endif()

# TODO(fase 1): find_package(rexglue) con un toolchain de Android (rexglue no trae preset de Android),
# añadir generated/default/*.cpp, games/<ranura>/src/*.cpp y enlazar con x360_platform.
