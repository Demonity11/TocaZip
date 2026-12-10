package com.tocazip.app.nucleo

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.content.FileProvider
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

/** A newer TocaZip release found on GitHub. */
data class NovaVersao(
    val versao: String,
    val urlApk: String?,   // APK for this phone's processor, or null (then open the page)
    val urlPagina: String,
    val notas: String,
)

/**
 * Checks GitHub for a newer TocaZip release, downloads the right APK and opens
 * the Android installer. Updates install over the current app because every
 * release is signed with the same key.
 */
object Atualizador {
    private const val API = "https://api.github.com/repos/Demonity11/TocaZip/releases/latest"
    private const val PAGINA = "https://github.com/Demonity11/TocaZip/releases/latest"

    fun versaoInstalada(ctx: Context): String =
        runCatching { ctx.packageManager.getPackageInfo(ctx.packageName, 0).versionName }.getOrNull().orEmpty()

    /** "v1.2.0" > "1.1.9"? Compares the numbers only. */
    fun maisNova(candidata: String, atual: String): Boolean {
        val a = Regex("\\d+").findAll(candidata).map { it.value.toInt() }.toList()
        val b = Regex("\\d+").findAll(atual).map { it.value.toInt() }.toList()
        if (a.isEmpty() || b.isEmpty()) return false
        for (i in 0 until maxOf(a.size, b.size)) {
            val x = a.getOrElse(i) { 0 }
            val y = b.getOrElse(i) { 0 }
            if (x != y) return x > y
        }
        return false
    }

    /** Picks the APK built for this phone's processor (falls back to the universal one). */
    fun escolherApk(assets: List<Pair<String, String>>, abis: List<String>): String? {
        val apks = assets.filter { (nome, _) -> nome.endsWith(".apk") }
        for (abi in abis) {
            apks.firstOrNull { (nome, _) -> nome.endsWith("-$abi.apk") }?.let { return it.second }
        }
        return apks.firstOrNull { (nome, _) -> nome.endsWith("-universal.apk") }?.second
    }

    /** Network call: run on a background thread. Null when up to date or offline. */
    fun verificar(ctx: Context): NovaVersao? = try {
        val json = JSONObject(abrir(API).inputStream.bufferedReader().use { it.readText() })
        val tag = json.optString("tag_name")
        val atual = versaoInstalada(ctx)
        if (json.optBoolean("draft") || json.optBoolean("prerelease") || !maisNova(tag, atual)) {
            null
        } else {
            val lista: JSONArray = json.optJSONArray("assets") ?: JSONArray()
            val assets = (0 until lista.length()).mapNotNull { i ->
                lista.optJSONObject(i)?.let { it.optString("name") to it.optString("browser_download_url") }
            }
            NovaVersao(
                versao = tag.removePrefix("v"),
                urlApk = escolherApk(assets, Build.SUPPORTED_ABIS.toList()),
                urlPagina = json.optString("html_url").ifBlank { PAGINA },
                notas = json.optString("body").take(1200),
            )
        }
    } catch (e: Exception) {
        null // never bother the user because the check failed
    }

    /** Downloads the APK to the app cache, reporting 0–100 %. Background thread. */
    fun baixar(ctx: Context, url: String, aoProgresso: (Int) -> Unit): File {
        val pasta = File(ctx.cacheDir, "atualizacao").apply { mkdirs() }
        pasta.listFiles()?.forEach { it.delete() }
        val destino = File(pasta, "TocaZip.apk")
        val parcial = File(pasta, "TocaZip.apk.part")
        val con = abrir(url)
        val total = con.contentLengthLong
        con.inputStream.use { entrada ->
            parcial.outputStream().use { saida ->
                val buffer = ByteArray(64 * 1024)
                var feito = 0L
                var ultimo = -1
                while (true) {
                    val n = entrada.read(buffer)
                    if (n < 0) break
                    saida.write(buffer, 0, n)
                    feito += n
                    if (total > 0) {
                        val pct = (feito * 100 / total).toInt()
                        if (pct != ultimo) { ultimo = pct; aoProgresso(pct) }
                    }
                }
            }
        }
        if (!parcial.renameTo(destino)) throw java.io.IOException("rename failed")
        return destino
    }

    /** Android 8+ asks once for permission to install apps from TocaZip. */
    fun podeInstalar(ctx: Context): Boolean =
        Build.VERSION.SDK_INT < Build.VERSION_CODES.O || ctx.packageManager.canRequestPackageInstalls()

    fun abrirPermissaoInstalar(ctx: Context) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            ctx.startActivity(
                Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:${ctx.packageName}"))
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            )
        }
    }

    /** Opens the system installer for the downloaded APK. */
    fun instalar(ctx: Context, apk: File) {
        val uri = FileProvider.getUriForFile(ctx, "${ctx.packageName}.arquivos", apk)
        ctx.startActivity(
            Intent(Intent.ACTION_VIEW)
                .setDataAndType(uri, "application/vnd.android.package-archive")
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK),
        )
    }

    fun abrirPagina(ctx: Context, url: String) {
        ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }

    private fun abrir(url: String): HttpURLConnection {
        var atual = url
        repeat(5) { // GitHub release assets redirect to a CDN
            val con = (URL(atual).openConnection() as HttpURLConnection).apply {
                connectTimeout = 15000
                readTimeout = 30000
                instanceFollowRedirects = true
                setRequestProperty("User-Agent", "TocaZip-Android")
                setRequestProperty("Accept", if (atual == API) "application/vnd.github+json" else "*/*")
            }
            val codigo = con.responseCode
            if (codigo in 300..399) {
                atual = con.getHeaderField("Location") ?: throw java.io.IOException("redirect without location")
                con.disconnect()
            } else if (codigo != 200) {
                con.disconnect()
                throw java.io.IOException("HTTP $codigo")
            } else {
                return con
            }
        }
        throw java.io.IOException("too many redirects")
    }
}
