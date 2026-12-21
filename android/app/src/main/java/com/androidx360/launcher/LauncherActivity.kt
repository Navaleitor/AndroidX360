package com.androidx360.launcher

import android.app.Activity
import android.app.NativeActivity
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import java.io.File

/**
 * Launcher mínimo: si el disco no está en files/game, pide la ISO o la carpeta del juego;
 * si está, abre el juego. El APK no lleva datos del juego: los pone el usuario desde su copia.
 */
class LauncherActivity : Activity() {
    private val gameDir by lazy { File(getExternalFilesDir(null), "game") }
    private lateinit var status: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        status = TextView(this)
        val pickIso = Button(this).apply {
            text = "Elegir ISO del juego"
            setOnClickListener {
                startActivityForResult(
                    Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE),
                    REQUEST_ISO,
                )
            }
        }
        val pickFolder = Button(this).apply {
            text = "Elegir carpeta del disco"
            setOnClickListener { startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), REQUEST_FOLDER) }
        }
        val play = Button(this).apply {
            text = "Jugar"
            setOnClickListener { startActivity(Intent(this@LauncherActivity, NativeActivity::class.java)) }
        }
        setContentView(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(status); addView(pickIso); addView(pickFolder); addView(play)
        })
        refresh()
    }

    private fun refresh() {
        val ready = File(gameDir, "default.xex").exists()
        status.text = if (ready) "Juego listo (${BuildConfig.SLOT})" else "Falta el juego: elige tu ISO o la carpeta del disco"
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        val uri: Uri = data?.data ?: return
        if (resultCode != RESULT_OK) return
        // TODO(fase 3): extraer la ISO (XDVDFS) o copiar la carpeta a files/game en segundo plano,
        // comprobar el Title ID contra game.toml y avisar si es otro juego.
        status.text = "Seleccionado: $uri (importación pendiente de implementar)"
    }

    companion object {
        private const val REQUEST_ISO = 1
        private const val REQUEST_FOLDER = 2
    }
}
