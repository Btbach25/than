plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

val repo = rootDir.parentFile
val thanVersion = Regex("""(?m)^version = "(.+)"$""").find(repo.resolve("pyproject.toml").readText())!!.groupValues[1]

android {
    namespace = "io.github.btbach25.than"
    compileSdk = 36

    defaultConfig {
        applicationId = "io.github.btbach25.than"
        minSdk = 28
        targetSdk = 36
        versionName = thanVersion
        versionCode = thanVersion.split(".").fold(0) { code, part -> code * 100 + part.toInt() }
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    // The same pictures as on the PC. Only the PC turns Than around, so the voxels stay out.
    sourceSets["main"].assets.srcDir(repo.resolve("than/assets/sprites"))
    sourceSets["main"].assets.srcDir(repo.resolve("than/assets/looks"))
    sourceSets["test"].resources.srcDir(repo.resolve("tests/shared"))
    androidResources { ignoreAssetsPattern = "!*.vox" }

    // Releases are signed with a key only the owner has. See CONTRIBUTING.md.
    System.getenv("THAN_KEYSTORE")?.takeIf(String::isNotEmpty)?.let { keystore ->
        signingConfigs.create("release") {
            storeFile = file(keystore)
            storePassword = System.getenv("THAN_KEYSTORE_PASSWORD")
            keyAlias = "than"
            keyPassword = System.getenv("THAN_KEYSTORE_PASSWORD")
        }
        buildTypes["release"].signingConfig = signingConfigs["release"]
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    buildFeatures { buildConfig = false }
    lint {
        warningsAsErrors = false
        abortOnError = true
        textReport = true
        // Newer versions are picked on purpose, not by a check that changes from day to day.
        disable += listOf("GradleDependency", "AndroidGradlePluginVersion", "NewerVersionAvailable", "OldTargetApi")
    }
}

kotlin { compilerOptions { jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17 } }

dependencies {
    implementation("com.google.android.gms:play-services-code-scanner:16.1.0")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20250517")
    androidTestImplementation("androidx.test:runner:1.7.0")
    androidTestImplementation("androidx.test.ext:junit:1.3.0")
}
