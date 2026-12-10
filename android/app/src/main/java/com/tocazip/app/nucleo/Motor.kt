package com.tocazip.app.nucleo

import android.content.Context
import com.yausername.ffmpeg.FFmpeg
import com.yausername.youtubedl_android.YoutubeDL
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.io.File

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

    /** Descompacta Python/yt-dlp/ffmpeg na primeira vez (leva alguns segundos). */
    fun iniciar(ctx: Context) {
        val app = ctx.applicationContext
        escopo.launch {
            // Restos de downloads interrompidos (app fechado à força, celular desligado...)
            app.cacheDir.listFiles()?.filter { it.isDirectory && it.name.startsWith("baixando_") }
                ?.forEach(File::deleteRecursively)
            try {
                YoutubeDL.getInstance().init(app)
                FFmpeg.init(app)
                val versao = YoutubeDL.getInstance().version(app).orEmpty()
                _versaoYtdlp.value = versao
                _pronto.value = true
                log(tr("log.ytdlp_ready", "v" to versao), NivelLog.OK)
            } catch (e: Exception) {
                val msg = tr("log.init_failed", "msg" to (e.message ?: e.javaClass.simpleName))
                _erroInicio.value = msg
                log(msg, NivelLog.ERRO)
            }
        }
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
        val eventos = object : Eventos {
            override fun log(texto: String, nivel: NivelLog) = this@Motor.log(texto, nivel)
            override fun progressoGeral(feito: Int, total: Int) =
                _estado.update { it.copy(feito = feito, total = total) }
            override fun progressoItem(pct: Float, texto: String) =
                _estado.update { it.copy(pctItem = pct.coerceIn(0f, 100f), textoItem = texto) }
            override fun status(texto: String) = _estado.update { it.copy(status = texto) }
        }
        val b = Baixador(ctx.applicationContext, cfg, eventos)
        baixador = b
        val fim: Fim = try {
            val r = b.executar()
            if (r.cancelado) log(tr("log.cancelled"), NivelLog.AVISO)
            else log(tr("log.saved", "path" to "${r.ondeFoiSalvo}/${r.nomeFinal}"), NivelLog.OK)
            Fim.Sucesso(r)
        } catch (e: ErroValidacao) {
            log(tr("log.error", "msg" to e.message.orEmpty()), NivelLog.ERRO)
            Fim.Erro(e.message.orEmpty())
        } catch (e: Exception) {
            val msg = traduzirErro(e.message)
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
            it.cancelar()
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
