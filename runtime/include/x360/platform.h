// Capa de plataforma: lo que el runtime necesita del sistema anfitrión (PC o Android).
// ReXGlue aporta el kernel, la memoria del invitado y la GPU/audio emulados; esta capa
// les da ventana/superficie Vulkan, entrada, audio de salida y rutas de archivos.
#pragma once

#include <cstdint>
#include <filesystem>
#include <string>

namespace x360 {

struct Paths {
  std::filesystem::path game;     // disco extraído (default.xex + datos)
  std::filesystem::path save;     // partidas y perfil
  std::filesystem::path cache;    // shaders traducidos, recetas de pipelines
  std::filesystem::path crash;    // crash.txt
};

struct PadState {
  uint16_t buttons = 0;           // máscara XINPUT_GAMEPAD_*
  uint8_t left_trigger = 0, right_trigger = 0;
  int16_t lx = 0, ly = 0, rx = 0, ry = 0;
};

class Platform {
 public:
  virtual ~Platform() = default;
  virtual const Paths& paths() const = 0;
  // Superficie nativa para Vulkan (ANativeWindow* en Android, ventana del PC).
  virtual void* native_window() = 0;
  virtual bool poll_pad(int index, PadState& out) = 0;
  virtual void log(const std::string& line) = 0;
  // Marca el hilo actual para los núcleos grandes (render, audio, hilos del juego en game.toml).
  virtual void set_thread_performance(const char* name) = 0;
};

Platform& platform();

// Lo implementa cada port: arranca el XEX recompilado con ReXGlue.
int run_game(Platform& platform);

}  // namespace x360
