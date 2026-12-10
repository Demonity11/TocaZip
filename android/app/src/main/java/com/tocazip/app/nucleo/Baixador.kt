package com.tocazip.app.nucleo

import android.content.Context
import android.os.StatFs
import com.yausername.youtubedl_android.YoutubeDL
import com.yausername.youtubedl_android.YoutubeDLRequest
import com.yausername.youtubedl_android.YoutubeDLResponse
import org.json.JSONObject
import java.io.BufferedOutputStream
import java.io.File
import java.util.zip.Deflater
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/**
 * O processo de download: mesma lógica do Baixador da versão de PC.
 * Roda numa thread de fundo (chamado pelo ServicoDownload).
 */
class Baixador(
    private val ctx: Context,
    private val cfg: Configuracao,
    private val ev: Eventos,
    /** Updates yt-dlp; returns true if a newer version was installed. */
    private val atualizarYtdlp: () -> Boolean = { false },
) {
    @Volatile private var cancelou = false
    private var jaTentouAtualizar = false
    @Volatile private var processoAtual: String? = null

    private data class Entrada(val id: String?, val titulo: String?, val url: String)

    fun cancelar() {
        cancelou = true
        processoAtual?.let { runCatching { YoutubeDL.getInstance().destroyProcessById(it) } }
    }

    private fun checar() {
        if (cancelou) throw Cancelado()
    }

    // ------------------------------------------------------------------
    // Execução do yt-dlp
    // ------------------------------------------------------------------

    private fun rodar(req: YoutubeDLRequest, aoProgresso: ((Float, String) -> Unit)? = null): YoutubeDLResponse {
        checar()
        val id = "tocazip-${System.nanoTime()}"
        processoAtual = id
        try {
            if (cancelou) throw Cancelado()
            return YoutubeDL.getInstance().execute(req, id) { progresso: Float, _: Long, linha: String ->
                aoProgresso?.invoke(progresso, linha)
            }
        } catch (e: Cancelado) {
            throw e
        } catch (e: Exception) {
            if (cancelou) throw Cancelado()
            throw e
        } finally {
            processoAtual = null
        }
    }

    private fun listarPlaylist(url: String): Pair<String, List<Entrada>> {
        ev.status(tr("dl.reading_playlist"))
        ev.log(tr("dl.querying_playlist"))
        val req = YoutubeDLRequest(url).apply {
            addOption("--flat-playlist")
            addOption("-J")
            addOption("--no-warnings")
            addOption("--socket-timeout", 20)
        }
        val json = JSONObject(rodar(req).out)
        val titulo = json.optString("title").ifBlank { "Playlist" }
        val lista = json.optJSONArray("entries")
        val entradas = mutableListOf<Entrada>()
        if (lista != null) {
            for (i in 0 until lista.length()) {
                val e = lista.optJSONObject(i) ?: continue
                val id = e.optString("id").ifBlank { null }
                val urlV = e.optString("url").takeIf { it.startsWith("http") }
                    ?: id?.let { "https://www.youtube.com/watch?v=$it" } ?: continue
                entradas += Entrada(id, e.optString("title").ifBlank { null }, urlV)
            }
        }
        if (entradas.isEmpty()) {
            throw ErroValidacao(tr("dl.playlist_empty"))
        }
        return titulo to entradas
    }

    /** Baixa um vídeo para a pasta temporária. Devolve (título, arquivos novos). */
    private fun baixarUma(url: String, tmp: File, prefixo: String): Pair<String?, List<File>> {
        val antes = tmp.list()?.toSet() ?: emptySet()
        val f = cfg.formato
        val req = YoutubeDLRequest(url).apply {
            addOption("-o", File(tmp, "$prefixo%(title)s.%(ext)s").absolutePath)
            addOption("--no-playlist")
            addOption("--no-warnings")
            addOption("--windows-filenames") // nomes válidos também em cartão SD e no PC
            addOption("--no-mtime")
            addOption("--retries", 5)
            addOption("--fragment-retries", 5)
            addOption("--socket-timeout", 30)
            val filtro = if (f.codec != null) filtroAfinacao(cfg.afinacao) else null
            if (f.codec == null) {
                addOption("-f", "bestaudio[ext=m4a]/bestaudio/best")
            } else {
                addOption(
                    "-f",
                    when {
                        // A filter needs re-encoding: never start from the same codec,
                        // otherwise yt-dlp just copies the audio and the filter fails
                        filtro != null && f == Formato.M4A -> "bestaudio[acodec^=opus]/bestaudio[ext=webm]/bestaudio/best"
                        filtro != null && f == Formato.OPUS -> "bestaudio[ext=m4a]/bestaudio[acodec^=mp4a]/bestaudio/best"
                        f == Formato.M4A -> "bestaudio[ext=m4a]/bestaudio/best"
                        f == Formato.OPUS -> "bestaudio[acodec=opus]/bestaudio/best"
                        else -> "bestaudio/best"
                    },
                )
                if (filtro != null) addOption("--postprocessor-args", "ExtractAudio:-af $filtro")
                addOption("-x")
                addOption("--audio-format", f.codec)
                addOption("--audio-quality", if (f.aceitaQualidade) "${cfg.qualidade}K" else "0")
                addOption("--embed-metadata")
                if (f.aceitaCapa) {
                    addOption("--embed-thumbnail")
                    addOption("--convert-thumbnails", "jpg")
                }
            }
        }
        rodar(req) { pct, linha ->
            when {
                linha.contains("[ExtractAudio]") || linha.contains("[Metadata]") ||
                    linha.contains("[EmbedThumbnail]") -> ev.progressoItem(100f, tr("dl.converting"))
                pct >= 0f -> ev.progressoItem(pct, tr("dl.downloading_pct", "pct" to pct.toInt()))
            }
        }
        val ignorar = listOf(".part", ".ytdl", ".jpg", ".webp", ".png", ".temp")
        val novos = (tmp.listFiles() ?: emptyArray())
            .filter { it.isFile && it.name !in antes && ignorar.none { ext -> it.name.endsWith(ext) } }
            .sortedBy { it.name }
        val titulo = novos.firstOrNull()?.name?.removePrefix(prefixo)?.substringBeforeLast('.')
        return titulo to novos
    }

    /** Errors that usually mean "this yt-dlp is outdated for YouTube". */
    private fun pareceBloqueio(mensagem: String?): Boolean {
        val t = traduzirErro(mensagem)
        return t == tr("err.403") || t == tr("err.bot") || t == tr("err.js") || t == tr("err.format")
    }

    /**
     * Downloads one song; if YouTube blocks it, updates yt-dlp once per run and
     * tries again, so the user does not have to find the "Update" button.
     */
    private fun baixarComNovaTentativa(url: String, tmp: File, prefixo: String): Pair<String?, List<File>> {
        try {
            return baixarUma(url, tmp, prefixo)
        } catch (e: Cancelado) {
            throw e
        } catch (e: Exception) {
            if (jaTentouAtualizar || !pareceBloqueio(e.message)) throw e
            jaTentouAtualizar = true
            ev.log(tr("dl.blocked_updating"), NivelLog.AVISO)
            ev.status(tr("dl.blocked_updating"))
            ev.progressoItem(0f, tr("dl.preparing"))
            if (!atualizarYtdlp()) throw e
            checar()
            ev.log(tr("dl.retrying"))
            return baixarUma(url, tmp, prefixo)
        }
    }

    // ------------------------------------------------------------------
    // Execução principal
    // ------------------------------------------------------------------

    fun executar(): Resultado {
        val destino = criarDestino(ctx, cfg.pastaUri)
        val tmp = File(ctx.cacheDir, "baixando_${System.currentTimeMillis()}").apply { mkdirs() }
        return try {
            if (cfg.modo == Modo.INDIVIDUAL) individual(destino, tmp) else paraZip(destino, tmp)
        } catch (e: Cancelado) {
            Resultado().apply { cancelado = true }
        } finally {
            tmp.deleteRecursively()
        }
    }

    private fun montarListaLinks(res: Resultado): List<Entrada> {
        val entradas = mutableListOf<Entrada>()
        val ids = mutableSetOf<String>()
        val nVideos = cfg.links.count { it.tipo == TipoLink.VIDEO }
        ev.log(tr("dl.links_received", "n" to cfg.links.size, "songs" to nVideos, "playlists" to cfg.links.size - nVideos))

        fun adicionar(e: Entrada) {
            val chave = e.id ?: idDoVideo(e.url) ?: e.url
            if (!ids.add(chave)) {
                ev.log(tr("dl.duplicate", "title" to (e.titulo ?: e.url)), NivelLog.AVISO)
                return
            }
            entradas += e
        }

        for (link in cfg.links) {
            checar()
            if (link.tipo == TipoLink.VIDEO) {
                adicionar(Entrada(idDoVideo(link.url), null, link.url))
                continue
            }
            try {
                val (titulo, itens) = listarPlaylist(link.url)
                ev.log(tr("dl.playlist_added", "title" to titulo, "n" to itens.size), NivelLog.OK)
                itens.forEach(::adicionar)
            } catch (e: Cancelado) {
                throw e
            } catch (e: Exception) {
                val motivo = if (e is ErroValidacao) e.message.orEmpty() else traduzirErro(e.message)
                res.falhas += tr("dl.playlist_label", "url" to link.url) to motivo
                ev.log(tr("dl.playlist_failed", "url" to link.url, "msg" to motivo), NivelLog.ERRO)
            }
        }
        if (entradas.isEmpty()) {
            throw ErroValidacao(tr("dl.links_nothing"))
        }
        return entradas
    }

    private fun paraZip(destino: Destino, tmp: File): Resultado {
        val res = Resultado()
        val entradas: List<Entrada>
        var nomeZip: String
        if (cfg.modo == Modo.LINKS) {
            entradas = montarListaLinks(res)
            nomeZip = cfg.nomeZip ?: "tocazip.zip"
        } else {
            val (titulo, itens) = listarPlaylist(cfg.url)
            entradas = itens
            ev.log(tr("dl.playlist_found", "title" to titulo, "n" to itens.size), NivelLog.OK)
            nomeZip = cfg.nomeZip ?: nomeZipDaPlaylist(titulo)
        }
        val livre = destino.nomeLivre(nomeZip)
        if (livre != nomeZip) {
            ev.log(tr("dl.zip_renamed", "old" to nomeZip, "new" to livre), NivelLog.AVISO)
        } else {
            ev.log(tr("dl.zip_name", "name" to nomeZip))
        }
        nomeZip = livre
        res.total = entradas.size + res.falhas.size

        avisarEspaco(entradas.size)

        val total = entradas.size
        val digitos = maxOf(2, total.toString().length)
        val arquivosOk = mutableListOf<File>()

        entradas.forEachIndexed { indice, ent ->
            checar()
            val i = indice + 1
            val n = i.toString().padStart(digitos, ' ')
            var titulo = ent.titulo ?: ent.url
            ev.progressoGeral(i - 1, total)
            ev.status("[$i/$total] ${ent.titulo ?: tr("dl.getting_title")}")
            ev.progressoItem(0f, tr("dl.preparing"))

            if (titulo == "[Private video]" || titulo == "[Deleted video]") {
                val motivo = if ("Private" in titulo) tr("dl.private") else tr("dl.deleted")
                res.falhas += titulo to motivo
                ev.log("✗ $n. $titulo — $motivo", NivelLog.ERRO)
                return@forEachIndexed
            }

            val prefixo = if (cfg.numerar) "${i.toString().padStart(digitos, '0')} - " else ""
            val (tituloReal, novos) = try {
                baixarComNovaTentativa(ent.url, tmp, prefixo)
            } catch (e: Cancelado) {
                throw e
            } catch (e: Exception) {
                val motivo = traduzirErro(e.message)
                res.falhas += titulo to motivo
                ev.log("✗ $n. $titulo — $motivo", NivelLog.ERRO)
                return@forEachIndexed
            }
            titulo = tituloReal ?: titulo
            if (novos.isEmpty()) {
                res.falhas += titulo to tr("dl.no_file")
                ev.log("✗ $n. $titulo — ${tr("dl.no_file_short")}", NivelLog.ERRO)
                return@forEachIndexed
            }
            arquivosOk += novos
            res.baixadas += titulo
            ev.log("✓ $n. $titulo", NivelLog.OK)
        }
        ev.progressoGeral(total, total)

        if (arquivosOk.isEmpty()) {
            throw ErroValidacao(tr("dl.none_downloaded"))
        }

        val ordenados = arquivosOk.sortedBy { it.name }
        val saida = compactar(destino, nomeZip, ordenados)
        res.nomeFinal = saida.nomeFinal
        res.uri = saida.uri
        res.mime = "application/zip"
        res.ondeFoiSalvo = destino.descricao

        if (cfg.manterArquivos) {
            val pastaSolta = destino.subpasta(nomeZip.removeSuffix(".zip"))
            ordenados.forEach { copiar(it, pastaSolta) }
            ev.log(tr("dl.loose_kept", "path" to pastaSolta.descricao))
        }
        return res
    }

    private fun compactar(destino: Destino, nomeZip: String, arquivos: List<File>): Saida {
        ev.status(tr("dl.creating_zip"))
        ev.log(tr("dl.compressing", "n" to arquivos.size))
        val saida = destino.criar(nomeZip, "application/zip")
        try {
            ZipOutputStream(BufferedOutputStream(saida.stream)).use { zip ->
                // Áudio já é comprimido: sem compressão é muito mais rápido e quase do mesmo tamanho
                zip.setLevel(Deflater.NO_COMPRESSION)
                arquivos.forEachIndexed { i, arq ->
                    checar()
                    zip.putNextEntry(ZipEntry(arq.name))
                    arq.inputStream().use { it.copyTo(zip) }
                    zip.closeEntry()
                    ev.progressoItem((i + 1) * 100f / arquivos.size, tr("dl.compressing_n", "i" to i + 1, "n" to arquivos.size))
                }
            }
            saida.concluir()
        } catch (t: Throwable) {
            saida.descartar()
            throw t
        }
        return saida
    }

    private fun copiar(arquivo: File, destino: Destino): Saida {
        val nome = destino.nomeLivre(arquivo.name)
        if (nome != arquivo.name) {
            ev.log(tr("dl.file_renamed", "old" to arquivo.name, "new" to nome), NivelLog.AVISO)
        }
        val saida = destino.criar(nome, mimeDe(nome))
        try {
            arquivo.inputStream().use { it.copyTo(saida.stream) }
            saida.concluir()
        } catch (t: Throwable) {
            saida.descartar()
            throw t
        }
        return saida
    }

    private fun individual(destino: Destino, tmp: File): Resultado {
        val res = Resultado().apply { total = 1; individual = true }
        ev.progressoGeral(0, 1)
        ev.status(tr("dl.downloading_song"))
        ev.progressoItem(0f, tr("dl.preparing"))
        ev.log(tr("dl.querying_song"))
        val (titulo, novos) = try {
            baixarComNovaTentativa(cfg.url, tmp, "")
        } catch (e: Cancelado) {
            throw e
        } catch (e: Exception) {
            throw ErroValidacao(traduzirErro(e.message))
        }
        if (novos.isEmpty()) throw ErroValidacao(tr("dl.no_file"))

        val saida = copiar(novos.first(), destino)
        res.nomeFinal = saida.nomeFinal
        res.uri = saida.uri
        res.mime = mimeDe(saida.nomeFinal)
        res.ondeFoiSalvo = destino.descricao
        res.baixadas += titulo ?: saida.nomeFinal.substringBeforeLast('.')
        ev.progressoGeral(1, 1)
        ev.log("✓ ${res.baixadas.first()}", NivelLog.OK)
        return res
    }

    private fun avisarEspaco(quantidade: Int) {
        val livreMb = runCatching { StatFs(ctx.cacheDir.path).availableBytes / (1024.0 * 1024.0) }
            .getOrDefault(Double.MAX_VALUE)
        val porMusica = if (cfg.formato == Formato.FLAC || cfg.formato == Formato.WAV) 35 else 8
        val estimativa = quantidade * porMusica * 2.0 // temporário + .zip
        if (livreMb < estimativa) {
            ev.log(tr("dl.low_space", "free" to livreMb.toInt(), "need" to estimativa.toInt()), NivelLog.AVISO)
        }
    }
}
