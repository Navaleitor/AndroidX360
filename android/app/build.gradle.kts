// Una app por juego: x360port pasa la ranura, el nombre, el paquete, las .so y SDL con -Px360.*
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

fun prop(name: String, default: String) = (project.findProperty(name) as String?) ?: default

val slot = prop("x360.slot", "template")
val label = prop("x360.label", "AndroidX360")
val nativeDir = prop("x360.nativeDir", "")
val sdlJava = prop("x360.sdlJava", "$rootDir/../third_party/src/rexglue-sdk/thirdparty/sdl3/android-project/app/src/main/java")

android {
    namespace = "com.androidx360.launcher"
    compileSdk = 35
    buildToolsVersion = "35.0.0"
    ndkVersion = "29.0.14206865"

    defaultConfig {
        applicationId = prop("x360.package", "com.androidx360.$slot")
        minSdk = 29
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
        ndk { abiFilters += "arm64-v8a" }
        resValue("string", "app_name", label)
        // Opciones del runtime propias del juego (game.toml), separadas por espacios.
        resValue("string", "x360_args", prop("x360.args", ""))
    }
    buildTypes {
        // APK de uso personal: firmado con la clave de depuración de cada máquina.
        release { signingConfig = signingConfigs.getByName("debug") }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    lint { checkReleaseBuilds = false }
    // El runtime carga sus módulos con dlopen desde la carpeta de la app: tienen que estar extraídos.
    packaging { jniLibs { useLegacyPackaging = true } }

    sourceSets["main"].java.srcDir(sdlJava)
    if (nativeDir.isNotEmpty()) {
        sourceSets["main"].jniLibs.srcDir(layout.buildDirectory.dir("x360-jni"))
    }
}

// Sync y no Copy: al cambiar de juego no quedan las .so del anterior.
val syncNativeLibs by tasks.registering(Sync::class) {
    onlyIf { nativeDir.isNotEmpty() }
    from(nativeDir) { include("*.so") }
    into(layout.buildDirectory.dir("x360-jni/arm64-v8a"))
}
tasks.named("preBuild") { dependsOn(syncNativeLibs) }