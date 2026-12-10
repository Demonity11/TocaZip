package com.tocazip.app.servico

import android.annotation.SuppressLint
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.app.ServiceCompat
import androidx.core.content.ContextCompat
import com.tocazip.app.MainActivity
import com.tocazip.app.R
import com.tocazip.app.nucleo.EstadoDownload
import com.tocazip.app.nucleo.Fim
import com.tocazip.app.nucleo.Motor
import com.tocazip.app.nucleo.tr
import kotlinx.coroutines.CoroutineExceptionHandler
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch

/**
 * Serviço em primeiro plano: mantém o download rodando com o app minimizado
 * ou com a tela desligada, mostrando o progresso numa notificação.
 */
class ServicoDownload : Service() {

    companion object {
        private const val CANAL_PROGRESSO = "downloads"
        private const val CANAL_FIM = "downloads_fim"
        private const val ID_PROGRESSO = 1
        private const val ID_FIM = 2
        private const val ACAO_CANCELAR = "com.tocazip.app.CANCELAR"

        fun iniciar(ctx: Context) {
            ContextCompat.startForegroundService(ctx, Intent(ctx, ServicoDownload::class.java))
        }
    }

    // Last line of defence: an unexpected error in the download must not close the app
    private val protecao = CoroutineExceptionHandler { _, erro ->
        Motor.log(tr("log.error", "msg" to (erro.message ?: erro.toString())), com.tocazip.app.nucleo.NivelLog.ERRO)
        emAndamento = false
        runCatching { pararServico() }
    }
    private val escopo = CoroutineScope(SupervisorJob() + Dispatchers.IO + protecao)
    private var trava: PowerManager.WakeLock? = null
    private var ultimaAtualizacao = 0L
    @Volatile private var emAndamento = false

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACAO_CANCELAR) {
            Motor.cancelar()
            return START_NOT_STICKY
        }
        criarCanais()
        val notif = notificacaoProgresso(EstadoDownload(rodando = true, status = tr("st.preparing")))
        ServiceCompat.startForeground(
            this, ID_PROGRESSO, notif,
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC else 0,
        )

        val cfg = Motor.pendente
        Motor.pendente = null
        if (emAndamento) {
            // Toque duplo em "Baixar": um download por vez; o atual continua
            return START_NOT_STICKY
        }
        if (cfg == null) {
            // Nada a fazer (ex.: o sistema recriou o serviço)
            pararServico()
            return START_NOT_STICKY
        }
        emAndamento = true

        trava = (getSystemService(Context.POWER_SERVICE) as PowerManager)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "TocaZip:download")
            .apply { acquire(6 * 60 * 60 * 1000L) } // no máximo 6 h

        escopo.launch {
            val observador = launch {
                Motor.estado.collect { estado ->
                    val agora = System.currentTimeMillis()
                    if (estado.rodando && agora - ultimaAtualizacao > 700) {
                        ultimaAtualizacao = agora
                        mostrar(ID_PROGRESSO, notificacaoProgresso(estado))
                    }
                }
            }
            try {
                Motor.executar(applicationContext, cfg)
            } finally {
                emAndamento = false
            }
            observador.cancel()
            notificarFim()
            pararServico()
        }
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        runCatching { trava?.takeIf { it.isHeld }?.release() }
        escopo.cancel()
        super.onDestroy()
    }

    private fun pararServico() {
        ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    // ------------------------------------------------------------------
    // Notificações
    // ------------------------------------------------------------------

    private fun criarCanais() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(
            NotificationChannel(CANAL_PROGRESSO, tr("ntf.channel_progress"), NotificationManager.IMPORTANCE_LOW)
                .apply { setShowBadge(false) },
        )
        nm.createNotificationChannel(
            NotificationChannel(CANAL_FIM, tr("ntf.channel_done"), NotificationManager.IMPORTANCE_DEFAULT),
        )
    }

    private fun abrirApp(): PendingIntent = PendingIntent.getActivity(
        this, 0,
        Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
    )

    private fun notificacaoProgresso(e: EstadoDownload) = NotificationCompat.Builder(this, CANAL_PROGRESSO)
        .setSmallIcon(R.drawable.ic_notificacao)
        .setContentTitle(if (e.total > 0) "TocaZip — ${e.feito}/${e.total}" else "TocaZip")
        .setContentText(e.status.ifBlank { tr("ntf.downloading") })
        .setSubText(e.textoItem.ifBlank { null })
        .setProgress(100, e.pctItem.toInt(), e.pctItem <= 0f)
        .setOngoing(true)
        .setOnlyAlertOnce(true)
        .setContentIntent(abrirApp())
        .addAction(
            0, tr("ntf.cancel"),
            PendingIntent.getService(
                this, 1,
                Intent(this, ServicoDownload::class.java).setAction(ACAO_CANCELAR),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
            ),
        )
        .build()

    private fun notificarFim() {
        val (titulo, texto) = when (val f = Motor.fim.value) {
            is Fim.Erro -> tr("ntf.failed") to f.mensagem
            is Fim.Sucesso -> {
                val r = f.resultado
                when {
                    r.cancelado -> return // o usuário cancelou: nada a avisar
                    r.individual -> tr("ntf.song_done") to r.nomeFinal
                    r.falhas.isEmpty() -> tr("ntf.done") to
                        tr("ntf.done_text", "n" to r.baixadas.size, "name" to r.nomeFinal)
                    else -> tr("ntf.done_warn") to tr(
                        "ntf.done_warn_text", "ok" to r.baixadas.size, "total" to r.total,
                        "name" to r.nomeFinal, "bad" to r.falhas.size,
                    )
                }
            }
            null -> return
        }
        val notif = NotificationCompat.Builder(this, CANAL_FIM)
            .setSmallIcon(R.drawable.ic_notificacao)
            .setContentTitle(titulo)
            .setContentText(texto)
            .setStyle(NotificationCompat.BigTextStyle().bigText(texto))
            .setAutoCancel(true)
            .setContentIntent(abrirApp())
            .build()
        mostrar(ID_FIM, notif)
    }

    @SuppressLint("MissingPermission")
    private fun mostrar(id: Int, notif: android.app.Notification) {
        // Sem a permissão de notificações (Android 13+), o download segue normalmente
        runCatching { NotificationManagerCompat.from(this).notify(id, notif) }
    }
}
