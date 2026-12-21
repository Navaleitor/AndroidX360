// Una app por juego: x360port pasa la ranura, el nombre, el paquete y libgame.so con -Px360.*
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

fun prop(name: String, default: String) = (project.findProperty(name) as String?) ?: default

val slot = prop("x360.slot", "template")
val label = prop("x360.label", "AndroidX360")
val nativeLib = prop("x360.nativeLib", "")

android {
    namespace = "com.androidx360.launcher"
    compileSdk = 35

    defaultConfig {
        applicationId = prop("x360.package", "com.androidx360.$slot")
        minSdk = 29
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
        ndk { abiFilters += "arm64-v8a" }
        resValue("string", "app_name", label)
        buildConfigField("String", "SLOT", "\"$slot\"")
    }
    buildFeatures { buildConfig = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    // libgame.so compilada por la etapa build-android.
    if (nativeLib.isNotEmpty()) {
        sourceSets["main"].jniLibs.srcDir(layout.buildDirectory.dir("x360-jni"))
    }
}

val copyNativeLib by tasks.registering(Copy::class) {
    onlyIf { nativeLib.isNotEmpty() }
    from(nativeLib)
    into(layout.buildDirectory.dir("x360-jni/arm64-v8a"))
}
tasks.named("preBuild") { dependsOn(copyNativeLib) }
