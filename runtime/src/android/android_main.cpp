// Punto de entrada en Android: la GameActivity/NativeActivity carga libgame.so y llama aquí.
#include <android/log.h>
#include <android/native_activity.h>

#include "x360/platform.h"

namespace {

class AndroidPlatform final : public x360::Platform {
 public:
  explicit AndroidPlatform(ANativeActivity* activity) {
    // files/ de la app: /sdcard/Android/data/<paquete>/files
    std::filesystem::path files = activity->externalDataPath ? activity->externalDataPath : activity->internalDataPath;
    paths_ = {files / "game", files / "save", files / "cache", files / "crash.txt"};
  }
  const x360::Paths& paths() const override { return paths_; }
  void* native_window() override { return window_; }
  bool poll_pad(int, x360::PadState&) override { return false; }  // TODO(fase 3): táctil + mandos
  void log(const std::string& line) override {
    __android_log_print(ANDROID_LOG_INFO, "x360", "%s", line.c_str());
  }
  void set_thread_performance(const char*) override {}  // TODO(fase 3): afinidad a núcleos grandes

  ANativeWindow* window_ = nullptr;

 private:
  x360::Paths paths_;
};

AndroidPlatform* g_platform = nullptr;

}  // namespace

x360::Platform& x360::platform() { return *g_platform; }

extern "C" void ANativeActivity_onCreate(ANativeActivity* activity, void*, size_t) {
  g_platform = new AndroidPlatform(activity);
  activity->callbacks->onNativeWindowCreated = [](ANativeActivity*, ANativeWindow* window) {
    g_platform->window_ = window;
    // TODO(fase 1): arrancar x360::run_game en su propio hilo la primera vez.
  };
  activity->callbacks->onNativeWindowDestroyed = [](ANativeActivity*, ANativeWindow*) {
    g_platform->window_ = nullptr;
  };
}
