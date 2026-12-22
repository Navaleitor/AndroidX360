package com.androidx360.launcher

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.OpenableColumns
import android.view.Gravity
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import java.io.File
import java.io.IOException
import kotlin.concurrent.thread

/** La ISO se monta tal cual, sin extraerla. */
fun gameImage(context: Context) = File(context.getExternalFilesDir(null), "game.iso")

/**
 * Launcher mínimo: si falta la ISO la pide y la copia; si está, abre el juego.
 * El APK no lleva datos del juego: los pone el usuario desde su copia.
 */
class LauncherActivity : Activity() {
    private val image by lazy { gameImage(this) }
    private lateinit var status: TextView
    private lateinit var pick: Button
    private lateinit var play: Button

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        status = TextView(this).apply { textSize = 18f; gravity = Gravity.CENTER }
        pick = Button(this).apply {
            text = "Elegir ISO del juego"
            setOnClickListener {
                startActivityForResult(
                    Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE),
                    REQUEST_ISO,
                )
            }
        }
        play = Button(this).apply {
            text = "Jugar"
            setOnClickListener { startActivity(Intent(this@LauncherActivity, GameActivity::class.java)) }
        }
        val column = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(48, 48, 48, 48)
            addView(status); addView(pick)
            graphicsOptions.forEach { addView(it.view(context)) }
            addView(play)
        }
        setContentView(ScrollView(this).apply { isFillViewport = true; addView(column) })
        refresh()
        if (savedInstanceState == null) autoPlay(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        autoPlay(intent)
    }

    // adb shell am start -n <paquete>/com.androidx360.launcher.LauncherActivity --ez play true
    private fun autoPlay(intent: Intent) {
        if (intent.getBooleanExtra("play", false) && image.exists()) play.performClick()
    }

    override fun onResume() {
        super.onResume()
        if (!copying) refresh()
    }

    private fun refresh() {
        val ready = image.exists()
        play.isEnabled = ready && !copying
        pick.isEnabled = !copying
        status.text = if (ready) "Juego listo" else "Falta el juego: elige la ISO de tu copia"
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        val uri = data?.data ?: return
        if (requestCode == REQUEST_ISO && resultCode == RESULT_OK) importIso(uri)
    }

    // TODO(fase 3): comprobar el Title ID contra game.toml y avisar si es otro juego.
    private fun importIso(uri: Uri) {
        val total = contentResolver.query(uri, arrayOf(OpenableColumns.SIZE), null, null, null)?.use {
            if (it.moveToFirst() && !it.isNull(0)) it.getLong(0) else 0L
        } ?: 0L
        // Se copia con otro nombre: una copia a medias nunca pasa por juego listo.
        val part = File(image.path + ".part")
        part.delete()
        if (total > part.parentFile!!.usableSpace) {
            status.text = "No hay espacio: hacen falta ${total shr 20} MB"
            return
        }
        copying = true
        refresh()
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        thread {
            val error = try {
                contentResolver.openInputStream(uri)!!.use { input -> part.outputStream().use { copy(input, it, total) } }
                if (part.renameTo(image)) null else "no se pudo guardar"
            } catch (e: IOException) {
                e.message ?: e.toString()
            } catch (e: SecurityException) {
                e.message ?: e.toString()
            }
            if (error != null) part.delete()
            runOnUiThread {
                copying = false
                window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                refresh()
                if (error != null) status.text = "Error al copiar la ISO: $error"
            }
        }
    }

    private fun copy(input: java.io.InputStream, output: java.io.OutputStream, total: Long) {
        val buffer = ByteArray(4 shl 20)
        var done = 0L
        while (true) {
            val n = input.read(buffer)
            if (n < 0) return
            output.write(buffer, 0, n)
            done += n
            val text = if (total > 0) "Copiando la ISO: ${done * 100 / total} %" else "Copiando la ISO: ${done shr 20} MB"
            runOnUiThread { status.text = text }
        }
    }

    companion object {
        private const val REQUEST_ISO = 1
        private var copying = false
    }
}