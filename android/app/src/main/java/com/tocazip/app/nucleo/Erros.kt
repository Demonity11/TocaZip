package com.tocazip.app.nucleo

/*
 * Turns technical yt-dlp messages into clear ones in the app language.
 * Same table as the desktop version, with tips adapted to phones.
 */

private val TRADUCOES: List<Pair<Regex, String>> = listOf(
    "private video|vídeo privado" to "err.private",
    "video unavailable|this video is not available|has been removed|account associated with this video has been terminated" to "err.unavailable",
    "sign in to confirm your age|age[- ]restricted|inappropriate for some users" to "err.age",
    "sign in to confirm you.?re not a bot" to "err.bot",
    "not available in your country|blocked it in your country|geo.?restrict" to "err.geo",
    "members[- ]only|join this channel" to "err.members",
    "premieres? in|live event will begin|this live event" to "err.premiere",
    "copyright" to "err.copyright",
    "the playlist does not exist|playlist.*(does not exist|unavailable)|unable to recognize playlist|404" to "err.playlist_missing",
    "http error 403|forbidden" to "err.403",
    "http error 429|too many requests" to "err.429",
    "getaddrinfo|name or service not known|temporary failure in name resolution|no address associated|unable to resolve host" to "err.dns",
    "timed out|timeout" to "err.timeout",
    "connection (reset|refused|aborted)|remote end closed|network is unreachable|software caused connection abort" to "err.connection",
    "certificate verify failed|ssl" to "err.ssl",
    "javascript runtime|js-runtimes|n challenge|signature (extraction|solving)" to "err.js",
    "ffmpeg|ffprobe|postprocessing" to "err.ffmpeg",
    "no space left|errno 28|enospc|disk full" to "err.disk",
    "permission denied|errno 13|eacces" to "err.permission",
    "requested format is not available" to "err.format",
).map { (padrao, chave) -> Regex(padrao) to chave }

private val PREFIXO_TECNICO = Regex("^\\s*(ERROR:\\s*)?(\\[[^\\]]+\\]\\s*)?([\\w-]{11}:\\s*)?")

fun traduzirErro(bruto: String?): String {
    val texto = bruto.orEmpty()
    // O stderr do yt-dlp mistura avisos e erros: olha primeiro só as linhas de erro
    val linhas = texto.lines().map { it.trim() }.filter { it.isNotEmpty() }
    val erros = linhas.filter { it.startsWith("ERROR") }
    val foco = when {
        erros.isNotEmpty() -> erros
        else -> linhas.filterNot { it.startsWith("WARNING") }.ifEmpty { linhas }
    }.joinToString("\n")
    val baixo = foco.lowercase()
    for ((padrao, chave) in TRADUCOES) {
        if (padrao.containsMatchIn(baixo)) return tr(chave)
    }
    val limpo = foco.lines().lastOrNull { it.isNotBlank() }.orEmpty().replace(PREFIXO_TECNICO, "").trim()
    return tr("err.unexpected", "msg" to limpo.take(300).ifBlank { tr("err.no_details") })
}
