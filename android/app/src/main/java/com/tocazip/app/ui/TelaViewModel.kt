package com.tocazip.app.ui

import android.app.Application
import android.content.Context
import android.net.Uri
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.tocazip.app.nucleo.AFINACAO_PADRAO
import com.tocazip.app.nucleo.AFINACOES
import com.tocazip.app.nucleo.Atualizador
import com.tocazip.app.nucleo.Configuracao
import com.tocazip.app.nucleo.ErroValidacao
import com.tocazip.app.nucleo.Formato
import com.tocazip.app.nucleo.I18n
import com.tocazip.app.nucleo.Modo
import com.tocazip.app.nucleo.Motor
import com.tocazip.app.nucleo.NivelLog
import com.tocazip.app.nucleo.NovaVersao
import com.tocazip.app.nucleo.Preferencias
import com.tocazip.app.nucleo.QUALIDADES
import com.tocazip.app.nucleo.contarLinks
import com.tocazip.app.nucleo.criarDestino
import com.tocazip.app.nucleo.guardarPermissaoPasta
import com.tocazip.app.nucleo.interpretarCompartilhado
import com.tocazip.app.nucleo.nomeDaPasta
import com.tocazip.app.nucleo.tr
import com.tocazip.app.nucleo.traduzirErro
import com.tocazip.app.nucleo.validarLinks
import com.tocazip.app.nucleo.validarNomeZip
import com.tocazip.app.nucleo.validarUrlPlaylist
import com.tocazip.app.nucleo.validarUrlVideo
import com.tocazip.app.servico.ServicoDownload
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** Um aviso simples (título + texto) mostrado num diálogo. */
data class Aviso(val titulo: String, val texto: String)

class TelaViewModel(app: Application) : AndroidViewModel(app) {
    private val prefs = Preferencias(app)

    var idioma by mutableStateOf(I18n.idioma)
        private set
    var modo by mutableStateOf(prefs.modo)
        private set
    var url by mutableStateOf("")
    var textoLinks by mutableStateOf("")
    var usarTitulo by mutableStateOf(prefs.usarTitulo)
        private set
    var nomePlaylist by mutableStateOf("")
    var nomeLinks by mutableStateOf(prefs.nomeLinks)
    var formato by mutableStateOf(prefs.formato)
        private set
    var qualidade by mutableStateOf(prefs.qualidade)
        private set
    var numerar by mutableStateOf(prefs.numerar)
        private set
    var manter by mutableStateOf(prefs.manter)
        private set
    var baixarAoCompartilhar by mutableStateOf(prefs.baixarAoCompartilhar)
        private set
    var pastaUri by mutableStateOf(prefs.pastaUri)
        private set
    var nomePasta by mutableStateOf(nomeDaPasta(app, prefs.pastaUri))
        private set
    var atualizando by mutableStateOf(false)
        private set
    var afinacao by mutableStateOf(prefs.afinacao)
        private set
    var verificarVersoes by mutableStateOf(prefs.verificarVersoes)
        private set

    /** Newer TocaZip found on GitHub (shown in a dialog), and its download progress. */
    var novaVersao by mutableStateOf<NovaVersao?>(null)
        private set
    var progressoAtualizacaoApp by mutableStateOf<Int?>(null)
        private set
    var aviso by mutableStateOf<Aviso?>(null)

    val contagem: Pair<Int, Int> by derivedStateOf { contarLinks(textoLinks) }

    // ---------------- alterações (já salvas nas preferências) ----------------

    fun mudarIdioma(codigo: String) {
        I18n.idioma = codigo
        prefs.idioma = I18n.idioma
        nomePasta = nomeDaPasta(getApplication(), pastaUri)
        idioma = I18n.idioma // recompõe a tela inteira no novo idioma
    }

    fun mudarModo(m: Modo) { modo = m; prefs.modo = m }
    fun mudarUsarTitulo(v: Boolean) { usarTitulo = v; prefs.usarTitulo = v }
    fun mudarFormato(f: Formato) { formato = f; prefs.formato = f }
    fun mudarQualidade(q: String) { if (q in QUALIDADES) { qualidade = q; prefs.qualidade = q } }
    fun mudarNumerar(v: Boolean) { numerar = v; prefs.numerar = v }
    fun mudarManter(v: Boolean) { manter = v; prefs.manter = v }
    fun mudarBaixarAoCompartilhar(v: Boolean) { baixarAoCompartilhar = v; prefs.baixarAoCompartilhar = v }
    fun mudarAfinacao(hz: Int) { if (hz in AFINACOES) { afinacao = hz; prefs.afinacao = hz } }
    fun mudarVerificarVersoes(v: Boolean) { verificarVersoes = v; prefs.verificarVersoes = v }

    init {
        // Look for a newer TocaZip on GitHub a moment after opening
        if (prefs.verificarVersoes) {
            viewModelScope.launch {
                delay(2500)
                val nova = withContext(Dispatchers.IO) { Atualizador.verificar(getApplication()) }
                if (nova != null) {
                    Motor.log(tr("log.app_update", "v" to nova.versao), NivelLog.OK)
                    novaVersao = nova
                }
            }
        }
    }

    fun dispensarNovaVersao() {
        if (progressoAtualizacaoApp == null) novaVersao = null
    }

    /** Downloads the APK for this phone and opens the Android installer. */
    fun atualizarApp(ctx: Context) {
        val nova = novaVersao ?: return
        if (progressoAtualizacaoApp != null) return
        val url = nova.urlApk
        if (url == null) {
            Atualizador.abrirPagina(ctx, nova.urlPagina)
            novaVersao = null
            return
        }
        if (!Atualizador.podeInstalar(ctx)) {
            aviso = Aviso(tr("app_upd.title", "v" to nova.versao), tr("app_upd.allow"))
            Atualizador.abrirPermissaoInstalar(ctx)
            return
        }
        progressoAtualizacaoApp = 0
        viewModelScope.launch {
            try {
                val apk = withContext(Dispatchers.IO) {
                    Atualizador.baixar(getApplication(), url) { pct ->
                        viewModelScope.launch { progressoAtualizacaoApp = pct }
                    }
                }
                progressoAtualizacaoApp = null
                novaVersao = null
                Atualizador.instalar(ctx, apk)
            } catch (e: Exception) {
                progressoAtualizacaoApp = null
                val msg = tr("app_upd.failed", "msg" to traduzirErro(e.message ?: e.toString()))
                Motor.log(msg, NivelLog.ERRO)
                aviso = Aviso(tr("app_upd.title", "v" to nova.versao), msg)
            }
        }
    }

    fun colar(texto: String) {
        val t = texto.trim()
        if (t.isEmpty()) {
            aviso = Aviso(tr("ui.paste.title"), tr("ui.clipboard_empty"))
            return
        }
        if (modo == Modo.LINKS) {
            // Acrescenta numa linha nova
            textoLinks = if (textoLinks.isBlank()) t else textoLinks.trimEnd() + "\n" + t
        } else {
            url = t
        }
    }

    fun definirPasta(uri: Uri) {
        val app = getApplication<Application>()
        try {
            guardarPermissaoPasta(app, uri)
        } catch (e: SecurityException) {
            aviso = Aviso(tr("ui.folder.title"), tr("ui.folder_denied"))
            return
        }
        pastaUri = uri.toString()
        prefs.pastaUri = pastaUri
        nomePasta = nomeDaPasta(app, pastaUri)
    }

    fun usarPastaPadrao() {
        pastaUri = null
        prefs.pastaUri = null
        nomePasta = nomeDaPasta(getApplication(), null)
    }

    /** Link recebido pelo "Compartilhar" de outro app (ex.: YouTube). */
    fun receberCompartilhado(texto: String) {
        val (m, conteudo) = interpretarCompartilhado(texto) ?: run {
            aviso = Aviso(tr("ui.share_bad.title"), tr("ui.share_bad"))
            return
        }
        if (Motor.ocupado) {
            aviso = Aviso(tr("ui.busy.title"), tr("ui.busy_share"))
            return
        }
        mudarModo(m)
        if (m == Modo.LINKS) textoLinks = conteudo else url = conteudo
        Motor.log(tr("log.shared"))
        if (baixarAoCompartilhar) iniciar()
    }

    // ---------------- download ----------------

    /** Equivale ao _validar() do PC: confere tudo antes de começar. */
    fun iniciar() {
        if (Motor.ocupado) return
        if (!Motor.pronto.value) {
            aviso = Aviso(tr("ui.wait.title"), Motor.erroInicio.value ?: tr("ui.wait"))
            return
        }
        val app = getApplication<Application>()
        var etapa = tr("ui.invalid_link")
        val cfg = try {
            var urlOk = ""
            var links = emptyList<com.tocazip.app.nucleo.Link>()
            var nomeZip: String? = null
            when (modo) {
                Modo.PLAYLIST -> {
                    urlOk = validarUrlPlaylist(url)
                    if (!usarTitulo) {
                        etapa = tr("ui.invalid_name")
                        nomeZip = validarNomeZip(nomePlaylist)
                    }
                }
                Modo.INDIVIDUAL -> urlOk = validarUrlVideo(url)
                Modo.LINKS -> {
                    etapa = tr("ui.invalid_links")
                    links = validarLinks(textoLinks)
                    etapa = tr("ui.invalid_name")
                    nomeZip = validarNomeZip(nomeLinks)
                    prefs.nomeLinks = nomeLinks
                }
            }
            etapa = tr("ui.invalid_folder")
            criarDestino(app, pastaUri) // confere se dá para gravar
            Configuracao(
                modo = modo, url = urlOk, links = links, nomeZip = nomeZip,
                formato = formato, qualidade = qualidade,
                numerar = numerar, manterArquivos = manter && modo != Modo.INDIVIDUAL,
                pastaUri = pastaUri,
                afinacao = if (formato == Formato.ORIGINAL) AFINACAO_PADRAO else afinacao,
            )
        } catch (e: ErroValidacao) {
            aviso = Aviso(etapa, e.message.orEmpty())
            return
        }
        Motor.pendente = cfg
        ServicoDownload.iniciar(app)
    }

    fun cancelar() = Motor.cancelar()

    fun atualizarYtdlp() {
        if (Motor.ocupado) {
            aviso = Aviso(tr("ui.update.title"), tr("ui.update_busy"))
            return
        }
        if (!Motor.pronto.value) return
        atualizando = true
        Motor.log(tr("log.update_checking"))
        viewModelScope.launch {
            try {
                val (versao, mudou) = withContext(Dispatchers.IO) { Motor.atualizarYtdlp(getApplication()) }
                if (mudou) {
                    Motor.log(tr("log.update_done", "v" to versao), NivelLog.OK)
                    aviso = Aviso(tr("ui.update.title"), tr("ui.update_done", "v" to versao))
                } else {
                    Motor.log(tr("log.update_latest", "v" to Motor.rotuloVersao(versao)), NivelLog.OK)
                    aviso = Aviso(tr("ui.update.title"), tr("ui.update_latest", "v" to Motor.rotuloVersao(versao)))
                }
            } catch (e: Exception) {
                val msg = traduzirErro(e.message)
                Motor.log(tr("log.update_failed", "msg" to msg), NivelLog.ERRO)
                aviso = Aviso(tr("ui.update.title"), msg)
            } finally {
                atualizando = false
            }
        }
    }
}
