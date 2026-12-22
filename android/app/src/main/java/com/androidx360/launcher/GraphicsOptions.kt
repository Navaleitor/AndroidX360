package com.androidx360.launcher

import android.content.Context
import android.view.View
import android.widget.AdapterView
import android.widget.ArrayAdapter
import android.widget.LinearLayout
import android.widget.Spinner
import android.widget.TextView

/** Opciones gráficas del launcher: cada elección añade argumentos del runtime. */
class GraphicsOption(val key: String, val title: String, val choices: List<Choice>) {
    class Choice(val label: String, vararg val args: String)

    // La primera elección es la de fábrica y no añade nada: manda lo que diga game.toml.
    fun selected(context: Context) = preferences(context).getInt(key, 0).coerceIn(choices.indices)

    fun view(context: Context) = LinearLayout(context).apply {
        orientation = LinearLayout.HORIZONTAL
        addView(TextView(context).apply { text = title; textSize = 16f }, LinearLayout.LayoutParams(0, -2, 1f))
        addView(Spinner(context).apply {
            adapter = ArrayAdapter(context, android.R.layout.simple_spinner_dropdown_item, choices.map { it.label })
            setSelection(selected(context))
            onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
                override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) {
                    // commit: el juego corre en otro proceso y lee del disco.
                    preferences(context).edit().putInt(key, position).commit()
                }

                override fun onNothingSelected(parent: AdapterView<*>?) {}
            }
        }, LinearLayout.LayoutParams(0, -2, 1.5f))
    }
}

private fun preferences(context: Context) = context.getSharedPreferences("graphics", Context.MODE_PRIVATE)

val graphicsOptions = listOf(
    GraphicsOption(
        "resolution", "Resolución", listOf(
            GraphicsOption.Choice("720p (original)"),
            GraphicsOption.Choice("720p con sombreado 2x1 (más fluido)", "--gpu.vulkan.shading_rate=2x1"),
            GraphicsOption.Choice("720p con sombreado 2x2 (el más fluido)", "--gpu.vulkan.shading_rate=2x2"),
        )
    ),
    GraphicsOption(
        "output", "Salida a la pantalla", listOf(
            GraphicsOption.Choice("Completa"),
            GraphicsOption.Choice("1920 de ancho", "--app_output_width=1920"),
            GraphicsOption.Choice("1280 de ancho (menos GPU)", "--app_output_width=1280"),
        )
    ),
    GraphicsOption(
        "filtering", "Filtrado de texturas", listOf(
            GraphicsOption.Choice("4x"),
            GraphicsOption.Choice("16x", "--gpu.anisotropic_override=5"),
            GraphicsOption.Choice("Apagado", "--gpu.anisotropic_override=0"),
        )
    ),
    GraphicsOption(
        "fps", "Límite de FPS", listOf(
            GraphicsOption.Choice("El del juego"),
            GraphicsOption.Choice("Sin límite", "--gpu.vulkan.swap_limit=0"),
        )
    ),
)

fun graphicsArgs(context: Context) = graphicsOptions.flatMap { it.choices[it.selected(context)].args.toList() }
