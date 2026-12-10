package com.tocazip.app.nucleo

import android.content.Context
import com.yausername.ffmpeg.FFmpeg
import com.yausername.youtubedl_android.YoutubeDL
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.io.File
import java.io.PrintWriter
import java.io.StringWriter
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

data class EstadoDownload(
    val rodando: Boolean = false,
    val status: String = "",
    val feito: Int = 0,
    val total: Int = 0,
    val pctItem: Float = 0f,
    val textoItem: String = "",
)

sealed class Fim {
    data class Sucesso(val resultado: Resultado) : Fim()
    data class Erro(val mensagem: String) : Fim()
}

/**
 * Estado global do app: inicialização do yt-dlp, download em andamento,
 * registro e resultado final. A tela e a notificação só observam daqui,
 * então o download continua mesmo se a tela for fechada.
 */
object Motor {
    private val escopo = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    private val _pronto = MutableStateFlow(false)
    val pronto: StateFlow<Boolean> = _pronto.asStateFlow()

    private val _erroInicio = MutableStateFlow<String?>(null)
    val erroInicio: StateFlow<String?> = _erroInicio.asStateFlow()

    private val _estado = MutableStateFlow(EstadoDownload())
    val estado: StateFlow<EstadoDownload> = _estado.asStateFlow()

    private val _log = MutableStateFlow<List<LinhaLog>>(emptyList())
    val log: StateFlow<List<LinhaLog>> = _log.asStateFlow()

    private val _fim = MutableStateFlow<Fim?>(null)
    val fim: StateFlow<Fim?> = _fim.asStateFlow()

    private val _versaoYtdlp = MutableStateFlow("")
    val versaoYtdlp: StateFlow<String> = _versaoYtdlp.asStateFlow()

    /** Stack trace of the last crash (shown once on the next start), or null. */
    private val _relatorioFalha = MutableStateFlow<String?>(null)
    val relatorioFalha: StateFlow<String?> = _relatorioFalha.asStateFlow()

    private const val ARQUIVO_FALHA = "ultima_falha.txt"
    private const val INTERVALO_ATUALIZACAO = 12 * 60 * 60 * 1000L // check yt-dlp at most every 12 h

    @Volatile private var jobAtualizacao: Job? = null

    /** Configuração entregue pela tela ao serviço. */
    @Volatile var pendente: Configuracao? = null

    @Volatile private var baixador: Baixador? = null

    val ocupado: Boolean get() = _estado.value.rodando

    fun log(texto: String, nivel: NivelLog = NivelLog.INFO) {
        _log.update { (it + LinhaLog(texto, nivel)).takeLast(400) }
    }

    fun consumirFim() {
        _fim.value = null
    }

    fun consumirRelatorioFalha() {
        _relatorioFalha.value = null
    }

    /**
     * If the app crashes, saves the error to a file before closing, so it can be
     * shown (and copied) on the next start instead of disappearing silently.
     */
    fun instalarCapturaDeFalhas(ctx: Context) {
        val app = ctx.applicationContext
        val anterior = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { thread, erro ->
            runCatching {
                val pilha = StringWriter().also { erro.printStackTrace(PrintWriter(it)) }.toString()
                val versaoApp = runCatching {
                    app.packageManager.getPackageInfo(app.packageName, 0).versionName
                }.getOrNull()
                val quando = SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(Date())
                File(app.filesDir, ARQUIVO_FALHA).writeText(
                    "TocaZip $versaoApp - Android ${android.os.Build.VERSION.RELEASE} " +
                        "(${android.os.Build.MANUFACTURER} ${android.os.Build.MODEL})\n" +
                        "$quando - thread \"${thread.name}\"\n\n$pilha",
                )
            }
            anterior?.uncaughtException(thread, erro)
        }
    }

    /** Text shown for the yt-dlp version (the library's own copy has no version number). */
    fun rotuloVersao(versao: String): String = versao.ifBlank { tr("ui.version_bundled") }

    /** Descompacta Python/yt-dlp/ffmpeg na primeira vez (leva alguns segundos). */
    fun iniciar(ctx: Context) {
        val app = ctx.applicationContext
        escopo.launch {
            // Restos de downloads interrompidos (app fechado à força, celular desligado...)
            app.cacheDir.listFiles()?.filter { it.isDirectory && it.name.startsWith("baixando_") }
                ?.forEach(File::deleteRecursively)

            // Crash report from the previous run
            val arqFalha = File(app.filesDir, ARQUIVO_FALHA)
            if (arqFalha.exists()) {
                _relatorioFalha.value = runCatching { arqFalha.readText() }.getOrNull()
                arqFalha.delete()
                log(tr("log.crash_found"), NivelLog.ERRO)
            }

            try {
                YoutubeDL.getInstance().init(app)
                FFmpeg.init(app)
                val versao = YoutubeDL.getInstance().version(app).orEmpty()
                _versaoYtdlp.value = versao
                _pronto.value = true
                log(tr("log.ytdlp_ready", "v" to rotuloVersao(versao)), NivelLog.OK)
            } catch (e: Throwable) {
                val msg = tr("log.init_failed", "msg" to (e.message ?: e.javaClass.simpleName))
                _erroInicio.value = msg
                log(msg, NivelLog.ERRO)
                return@launch
            }
            atualizarAutomaticamente(app)
        }
    }

    /**
     * YouTube changes often and the yt-dlp bundled in the library gets blocked (HTTP 403),
     * so check for a new yt-dlp in the background when the app opens (at most every 12 h).
     */
    private fun atualizarAutomaticamente(app: Context) {
        val prefs = Preferencias(app)
        val agora = System.currentTimeMillis()
        val nuncaAtualizou = _versaoYtdlp.value.isBlank()
        if (!nuncaAtualizou && agora - prefs.ultimaAtualizacao < INTERVALO_ATUALIZACAO) return
        jobAtualizacao = escopo.launch {
            log(tr("log.update_checking"))
            try {
                val (versao, mudou) = atualizarYtdlp(app)
                prefs.ultimaAtualizacao = agora
                log(
                    if (mudou) tr("log.update_done", "v" to versao) else tr("log.update_latest", "v" to rotuloVersao(versao)),
                    NivelLog.OK,
                )
            } catch (e: Throwable) {
                log(tr("log.auto_update_failed", "msg" to traduzirErro(e.message ?: e.toString())), NivelLog.AVISO)
            }
        }
    }

    /** Used by the downloader when YouTube blocks a song: update yt-dlp now. True if a new version was installed. */
    fun atualizarDuranteDownload(ctx: Context): Boolean = try {
        val (versao, mudou) = atualizarYtdlp(ctx)
        if (mudou) {
            Preferencias(ctx).ultimaAtualizacao = System.currentTimeMillis()
            log(tr("log.update_done", "v" to versao), NivelLog.OK)
        } else {
            log(tr("log.update_latest", "v" to rotuloVersao(versao)), NivelLog.AVISO)
        }
        mudou
    } catch (e: Throwable) {
        log(tr("log.update_failed", "msg" to traduzirErro(e.message ?: e.toString())), NivelLog.ERRO)
        false
    }

    /** Roda o download inteiro (chamado pelo serviço numa thread de fundo). */
    fun executar(ctx: Context, cfg: Configuracao) {
        _fim.value = null
        _estado.value = EstadoDownload(rodando = true, status = tr("st.preparing"))
        log("─".repeat(30))
        log(
            if (cfg.modo == Modo.INDIVIDUAL) tr("log.start_single", "fmt" to cfg.formato.rotulo)
            else tr("log.start_mode", "mode" to cfg.modo.rotulo.lowercase(), "fmt" to cfg.formato.rotulo),
        )
        if (cfg.afinacao != AFINACAO_PADRAO && cfg.formato != Formato.ORIGINAL) {
            log(tr("log.tuning", "hz" to cfg.afinacao))
        }
        val eventos = object : Eventos {
            override fun log(texto: String, nivel: NivelLog) = this@Motor.log(texto, nivel)
            override fun progressoGeral(feito: Int, total: Int) =
                _estado.update { it.copy(feito = feito, total = total) }
            override fun progressoItem(pct: Float, texto: String) =
                _estado.update { it.copy(pctItem = pct.coerceIn(0f, 100f), textoItem = texto) }
            override fun status(texto: String) = _estado.update { it.copy(status = texto) }
        }
        // A yt-dlp update started at app launch must finish before downloading
        jobAtualizacao?.takeIf { it.isActive }?.let { job ->
            log(tr("log.waiting_update"))
            runBlocking { job.join() }
        }
        val app = ctx.applicationContext
        val b = Baixador(app, cfg, eventos) { atualizarDuranteDownload(app) }
        baixador = b
        val fim: Fim = try {
            val r = b.executar()
            if (r.cancelado) log(tr("log.cancelled"), NivelLog.AVISO)
            else log(tr("log.saved", "path" to "${r.ondeFoiSalvo}/${r.nomeFinal}"), NivelLog.OK)
            Fim.Sucesso(r)
        } catch (e: ErroValidacao) {
            log(tr("log.error", "msg" to e.message.orEmpty()), NivelLog.ERRO)
            Fim.Erro(e.message.orEmpty())
        } catch (e: Throwable) {
            // Never let an unexpected error escape and close the app
            val msg = traduzirErro(e.message ?: e.toString())
            log(tr("log.error", "msg" to msg), NivelLog.ERRO)
            Fim.Erro(msg)
        } finally {
            baixador = null
        }
        _estado.value = EstadoDownload(rodando = false)
        _fim.value = fim
    }

    fun cancelar() {
        baixador?.let {
            log(tr("log.cancel_requested"), NivelLog.AVISO)
            _estado.update { e -> e.copy(status = tr("st.cancelling")) }
            // Stopping the yt-dlp process can take a while: never do it on the screen's thread
            Thread({ runCatching { it.cancelar() } }, "TocaZip-cancelar").start()
        }
    }

    /** Atualiza o yt-dlp dentro do app. Devolve (versão, mudou). */
    fun atualizarYtdlp(ctx: Context): Pair<String, Boolean> {
        val app = ctx.applicationContext
        val status = YoutubeDL.getInstance().updateYoutubeDL(app)
        val versao = YoutubeDL.getInstance().version(app).orEmpty()
        _versaoYtdlp.value = versao
        return versao to (status?.name == "DONE")
    }
}
