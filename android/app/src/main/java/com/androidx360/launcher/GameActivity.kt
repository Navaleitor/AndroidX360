package com.androidx360.launcher

import android.os.Bundle
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.widget.RelativeLayout
import java.io.File
import org.libsdl.app.SDLActivity

/**
 * El juego: SDL carga libmain.so (código recompilado) y llama a SDL_main con estos argumentos.
 * Corre en su propio proceso, así cada partida arranca limpia y un cierre no tumba el launcher.
 */
class GameActivity : SDLActivity() {
    override fun getLibraries() = arrayOf("c++_shared", "SDL3", "main")

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Superficie más pequeña que la pantalla: la amplía el compositor de Android, sin coste de GPU.
        val width = runtimeArgs().lastOrNull { it.startsWith(OUTPUT_WIDTH) }
            ?.removePrefix(OUTPUT_WIDTH)?.toIntOrNull() ?: return
        val screen = resources.displayMetrics
        val long = maxOf(screen.widthPixels, screen.heightPixels)
        val short = minOf(screen.widthPixels, screen.heightPixels)
        if (width !in 640 until long) return
        val surface = mSurface ?: return
        // Sin MATCH_PARENT la vista se encogería al tamaño del búfer en lugar de ampliarlo.
        surface.layoutParams = RelativeLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT)
        surface.holder.setFixedSize(width, width * short / long)
    }

    override fun getArguments() = runtimeArgs().filterNot { it.startsWith(OUTPUT_WIDTH) }.toTypedArray()

    private fun runtimeArgs(): List<String> {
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
        args += getString(R.string.x360_args).split(' ').filter { it.startsWith("--") }
        args += graphicsArgs(this)
        // Opciones extra para pruebas, una por línea; la última repetición de una opción manda.
        val extra = File(files, "args.txt")
        if (extra.exists()) args += extra.readLines().map { it.trim() }.filter { it.startsWith("--") }
        return args
    }

    private companion object {
        /** Argumento propio de la app, no del runtime. */
        const val OUTPUT_WIDTH = "--app_output_width="
    }
}