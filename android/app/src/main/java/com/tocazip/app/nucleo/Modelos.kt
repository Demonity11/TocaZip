package com.tocazip.app.nucleo

import android.net.Uri

/** Os três modos do TocaZip (os mesmos da versão de PC). */
enum class Modo(private val chave: String) {
    PLAYLIST("playlist"),
    INDIVIDUAL("single"),
    LINKS("links"),
    ;

    val rotulo: String get() = tr("mode.$chave")

    /** Text of this mode on the screen: texto("button") -> tr("ui.links.button") */
    fun texto(campo: String): String = tr("ui.$chave.$campo")
}

/**
 * Formatos de saída.
 * codec = argumento de --audio-format do yt-dlp (null = sem conversão).
 */
enum class Formato(
    val codec: String?,
    val aceitaQualidade: Boolean,
    val aceitaCapa: Boolean,
) {
    MP3("mp3", true, true),
    M4A("m4a", true, true),
    OPUS("opus", true, true),
    FLAC("flac", false, true),
    WAV("wav", false, false),
    ORIGINAL(null, false, false),
    ;

    val rotulo: String get() = codec ?: tr("fmt.original")
}

/** Bitrates (kbps) passed to yt-dlp. */
val QUALIDADES: List<String> = listOf("320", "256", "192", "128")
const val QUALIDADE_PADRAO = "192"

fun rotuloQualidade(kbps: String): String = tr("q.$kbps")

enum class TipoLink { VIDEO, PLAYLIST }

data class Link(val tipo: TipoLink, val url: String)

data class Configuracao(
    val modo: Modo,
    val url: String = "",                 // playlist ou música (modos PLAYLIST/INDIVIDUAL)
    val links: List<Link> = emptyList(),  // modo LINKS
    val nomeZip: String? = null,          // validado, com .zip; null = título da playlist
    val formato: Formato = Formato.MP3,
    val qualidade: String = "192",
    val numerar: Boolean = true,
    val manterArquivos: Boolean = false,
    val pastaUri: String? = null,         // null = Download/TocaZip
)

enum class NivelLog { INFO, OK, AVISO, ERRO }

data class LinhaLog(val texto: String, val nivel: NivelLog)

class Resultado {
    var total = 0
    val baixadas = mutableListOf<String>()
    val falhas = mutableListOf<Pair<String, String>>() // (título, motivo)
    var cancelado = false
    var individual = false
    var nomeFinal = ""        // nome do .zip ou da música salva
    var ondeFoiSalvo = ""     // descrição da pasta
    var uri: Uri? = null      // para "Abrir"/"Compartilhar" (pode ser null)
    var mime = ""
}

/** Erro de entrada do usuário, com mensagem pronta para exibição. */
class ErroValidacao(mensagem: String) : Exception(mensagem)

/** Lançada internamente quando o usuário cancela. */
class Cancelado : Exception("Cancelado")

/** Callbacks chamados pela thread de download. */
interface Eventos {
    fun log(texto: String, nivel: NivelLog = NivelLog.INFO)
    fun progressoGeral(feito: Int, total: Int)
    fun progressoItem(pct: Float, texto: String)
    fun status(texto: String)
}
