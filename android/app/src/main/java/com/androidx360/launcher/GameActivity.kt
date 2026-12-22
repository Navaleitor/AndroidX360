package com.androidx360.launcher

import java.io.File
import org.libsdl.app.SDLActivity

/**
 * El juego: SDL carga libmain.so (código recompilado) y llama a SDL_main con estos argumentos.
 * Corre en su propio proceso, así cada partida arranca limpia y un cierre no tumba el launcher.
 */
class GameActivity : SDLActivity() {
    override fun getLibraries() = arrayOf("c++_shared", "SDL3", "main")

    override fun getArguments(): Array<String> {
        val files = getExternalFilesDir(null)!!
        val args = mutableListOf(
            "--title.game_root=${gameImage(this)}",
            "--app.user_root=${File(files, "user")}",
            "--app.log_root=${File(files, "logs")}",
            "--gpu.driver=vulkan",
            // Los geometry shaders son lentos en las GPU móviles: el runtime los sustituye.
            "--gpu.vulkan.force_expand_point_sprites_in_vs=true",
            "--gpu.vulkan.force_expand_rectangle_lists_in_vs=true",
            "--gpu.vulkan.force_convert_quad_lists_to_triangle_lists=true",
        )
        // Opciones extra para pruebas, una por línea; la última repetición de una opción manda.
        val extra = File(files, "args.txt")
        if (extra.exists()) args += extra.readLines().map { it.trim() }.filter { it.startsWith("--") }
        return args.toTypedArray()
    }
}