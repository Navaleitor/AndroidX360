// Punto de entrada en el PC: sirve para la prueba de arranque (etapa boot-test).
#include <cstdio>
#include <cstdlib>

#include "x360/platform.h"

namespace {

class HostPlatform final : public x360::Platform {
 public:
  HostPlatform() {
    const char* game = std::getenv("X360_GAME_DIR");
    paths_.game = game ? game : "game";
    paths_.save = "save";
    paths_.cache = "cache";
    paths_.crash = "crash.txt";
  }
  const x360::Paths& paths() const override { return paths_; }
  void* native_window() override { return nullptr; }  // TODO(fase 1): ventana SDL/GLFW
  bool poll_pad(int, x360::PadState&) override { return false; }
  void log(const std::string& line) override { std::fprintf(stderr, "%s\n", line.c_str()); }
  void set_thread_performance(const char*) override {}

 private:
  x360::Paths paths_;
};

}  // namespace

x360::Platform& x360::platform() {
  static HostPlatform instance;
  return instance;
}

int main() { return x360::run_game(x360::platform()); }
