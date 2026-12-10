package com.tocazip.app.nucleo

import java.net.URLDecoder

/*
 * Validações de entrada: tradução direta do nucleo.py da versão de PC.
 * Só usa Kotlin puro (nada de Android), então as regras são idênticas.
 */

private val HOSTS_YOUTUBE = setOf(
    "youtube.com", "www.youtube.com", "m.youtube.com",
    "music.youtube.com", "youtu.be", "www.youtu.be",
)

private val NOMES_RESERVADOS_WINDOWS: Set<String> =
    setOf("CON", "PRN", "AUX", "NUL") +
        (1..9).map { "COM$it" } + (1..9).map { "LPT$it" }

/** Proibidos no Windows; mantidos para o .zip funcionar se for levado ao PC. */
private const val CARACTERES_PROIBIDOS = "<>:\"/\\|?*"

private val ID_VIDEO = Regex("^[A-Za-z0-9_-]{11}$")
private val ID_LISTA = Regex("^[A-Za-z0-9_-]{10,64}$")
private val SEPARADORES = Regex("[\\s,;]+")

private class PartesUrl(val host: String, val caminho: String, val query: Map<String, String>)

private fun partesUrl(bruta: String): PartesUrl? {
    var url = bruta.trim()
    if (!Regex("^https?://", RegexOption.IGNORE_CASE).containsMatchIn(url)) url = "https://$url"
    val m = Regex("^https?://([^/?#]+)([^?#]*)(\\?[^#]*)?", RegexOption.IGNORE_CASE).find(url)
        ?: return null
    val host = m.groupValues[1].substringAfterLast('@').substringBefore(':').lowercase()
    val query = mutableMapOf<String, String>()
    m.groupValues[3].removePrefix("?").split('&').filter { it.isNotEmpty() }.forEach { par ->
        val chave = par.substringBefore('=')
        val valor = par.substringAfter('=', "")
        if (chave !in query) {
            query[chave] = try { URLDecoder.decode(valor, "UTF-8") } catch (e: Exception) { valor }
        }
    }
    return PartesUrl(host, m.groupValues[2], query)
}

/** Valida uma URL de playlist e devolve https://www.youtube.com/playlist?list=ID */
fun validarUrlPlaylist(url: String): String {
    if (url.isBlank()) throw ErroValidacao(tr("val.playlist_empty"))
    val p = partesUrl(url) ?: throw ErroValidacao(tr("val.url_invalid"))
    if (p.host !in HOSTS_YOUTUBE) {
        throw ErroValidacao(tr("val.not_youtube_playlist", "host" to p.host.ifEmpty { url.trim() }))
    }
    val lista = p.query["list"].orEmpty().trim()
    if (lista.isEmpty()) {
        throw ErroValidacao(tr("val.no_list"))
    }
    if (lista in setOf("WL", "LL", "LM")) {
        throw ErroValidacao(tr("val.personal_list"))
    }
    if (!ID_LISTA.matches(lista)) {
        throw ErroValidacao(tr("val.list_id_bad", "id" to lista))
    }
    if (lista.startsWith("RD") || lista.startsWith("UL")) {
        throw ErroValidacao(tr("val.mix"))
    }
    return "https://www.youtube.com/playlist?list=$lista"
}

/** ID de 11 caracteres de qualquer formato de link de vídeo, ou null. */
fun idDoVideo(url: String): String? {
    val p = partesUrl(url) ?: return null
    if (p.host !in HOSTS_YOUTUBE) return null
    val bruto: String = if (p.host.endsWith("youtu.be")) {
        p.caminho.trim('/').substringBefore('/')
    } else {
        p.query["v"]?.takeIf { it.isNotBlank() }
            ?: Regex("^/(shorts|embed|live|v)/([^/?#]+)").find(p.caminho)?.groupValues?.get(2)
            ?: ""
    }
    val candidato = bruto.trim()
    return candidato.takeIf { ID_VIDEO.matches(it) }
}

/** Valida o link de uma música e devolve https://www.youtube.com/watch?v=ID */
fun validarUrlVideo(url: String): String {
    if (url.isBlank()) throw ErroValidacao(tr("val.song_empty"))
    val p = partesUrl(url) ?: throw ErroValidacao(tr("val.url_invalid"))
    if (p.host !in HOSTS_YOUTUBE) {
        throw ErroValidacao(tr("val.not_youtube_video", "host" to p.host.ifEmpty { url.trim() }))
    }
    val id = idDoVideo(url)
    if (id == null) {
        if (!p.query["list"].isNullOrBlank()) {
            throw ErroValidacao(tr("val.is_playlist"))
        }
        throw ErroValidacao(tr("val.no_video_id"))
    }
    return "https://www.youtube.com/watch?v=$id"
}

private fun normalizar(bruto: String): Link =
    if (idDoVideo(bruto) != null) Link(TipoLink.VIDEO, validarUrlVideo(bruto))
    else Link(TipoLink.PLAYLIST, validarUrlPlaylist(bruto))

/** Extrai os pedaços que parecem links de um texto qualquer. */
fun separarLinks(texto: String): List<String> =
    texto.split(SEPARADORES).map { it.trim() }.filter { it.isNotEmpty() }

/**
 * Valida vários links (músicas e/ou playlists) e devolve a lista sem repetidos,
 * na ordem colada. Lança ErroValidacao listando os links com problema.
 */
fun validarLinks(texto: String): List<Link> {
    val pedacos = separarLinks(texto)
    if (pedacos.isEmpty()) throw ErroValidacao(tr("val.links_empty"))
    val links = mutableListOf<Link>()
    val vistos = mutableSetOf<String>()
    val erros = mutableListOf<String>()
    pedacos.forEachIndexed { i, bruto ->
        try {
            val link = normalizar(bruto)
            if (vistos.add(link.url)) links += link
        } catch (e: ErroValidacao) {
            val curto = if (bruto.length <= 50) bruto else bruto.take(47) + "..."
            erros += tr("val.links_item", "i" to i + 1, "link" to curto, "msg" to e.message.orEmpty().lineSequence().first())
        }
    }
    if (erros.isNotEmpty()) {
        val extra = if (erros.size > 6) tr("val.links_more", "n" to erros.size - 6) else ""
        throw ErroValidacao(
            tr(
                "val.links_bad", "bad" to erros.size, "total" to pedacos.size,
                "list" to erros.take(6).joinToString("\n"), "more" to extra,
            ),
        )
    }
    return links
}

/** Contagem rápida para a interface: (válidos sem repetidos, inválidos). */
fun contarLinks(texto: String): Pair<Int, Int> {
    var invalidos = 0
    val vistos = mutableSetOf<String>()
    for (bruto in separarLinks(texto)) {
        try {
            vistos += normalizar(bruto).url
        } catch (e: ErroValidacao) {
            invalidos++
        }
    }
    return vistos.size to invalidos
}

/** Valida o nome escolhido para o .zip e devolve-o com a extensão. */
fun validarNomeZip(bruto: String): String {
    var nome = bruto.trim()
    if (nome.lowercase().endsWith(".zip")) nome = nome.dropLast(4).trimEnd()
    if (nome.isEmpty()) throw ErroValidacao(tr("val.name_empty"))
    val ruins = nome.filter { it in CARACTERES_PROIBIDOS || it.code < 32 }.toSet()
    if (ruins.isNotEmpty()) {
        val mostrar = ruins.joinToString(" ") { if (it.code < 32) tr("val.invisible") else it.toString() }
        throw ErroValidacao(
            tr("val.name_chars", "chars" to mostrar, "forbidden" to CARACTERES_PROIBIDOS.toList().joinToString(" ")),
        )
    }
    if (nome.endsWith(".")) throw ErroValidacao(tr("val.name_dot"))
    if (nome.substringBefore('.').uppercase() in NOMES_RESERVADOS_WINDOWS) {
        throw ErroValidacao(tr("val.name_reserved", "name" to nome))
    }
    if (nome.length > 150) throw ErroValidacao(tr("val.name_long"))
    return "$nome.zip"
}

/** Deixa um texto (título) seguro para nome de arquivo, de forma legível. */
fun nomeSeguro(texto: String, limite: Int = 120): String {
    var t = texto.replace(":", " -").replace("\"", "'")
    t = t.replace(Regex("[/\\\\|]"), "-")
    t = t.replace(Regex("[<>?*\\x00-\\x1f]"), "").trim(' ', '.')
    t = t.replace(Regex("\\s+"), " ")
    return t.take(limite).trimEnd(' ', '.').ifEmpty { "sem_titulo" }
}

/** Nome do .zip a partir do título da playlist. */
fun nomeZipDaPlaylist(titulo: String): String {
    var nome = if (titulo.isBlank()) "" else nomeSeguro(titulo)
    if (nome.isEmpty() || nome == "sem_titulo") nome = "playlist"
    if (nome.substringBefore('.').uppercase() in NOMES_RESERVADOS_WINDOWS) nome = "_$nome"
    return "$nome.zip"
}

/** Interpreta um texto compartilhado (ex.: do app do YouTube) e sugere o modo. */
fun interpretarCompartilhado(texto: String): Pair<Modo, String>? {
    val urls = Regex("https?://\\S+").findAll(texto).map { it.value.trimEnd(')', ']', '.', ',') }.toList()
        .ifEmpty { separarLinks(texto).filter { "youtu" in it } }
    if (urls.isEmpty()) return null
    if (urls.size > 1) return Modo.LINKS to urls.joinToString("\n")
    val url = urls.first()
    return if (idDoVideo(url) != null) Modo.INDIVIDUAL to url else Modo.PLAYLIST to url
}
