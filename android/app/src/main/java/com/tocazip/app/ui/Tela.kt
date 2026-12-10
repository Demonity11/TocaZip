@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)

package com.tocazip.app.ui

import android.Manifest
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowDropDown
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.key
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.tocazip.app.nucleo.Fim
import com.tocazip.app.nucleo.Formato
import com.tocazip.app.nucleo.I18n
import com.tocazip.app.nucleo.Modo
import com.tocazip.app.nucleo.Motor
import com.tocazip.app.nucleo.NivelLog
import com.tocazip.app.nucleo.QUALIDADES
import com.tocazip.app.nucleo.Resultado
import com.tocazip.app.nucleo.precisaPermissaoArmazenamento
import com.tocazip.app.nucleo.AFINACOES
import com.tocazip.app.nucleo.rotuloAfinacao
import com.tocazip.app.nucleo.rotuloQualidade
import com.tocazip.app.nucleo.tr

private val Rosa = Color(0xFFD6336C)
private val Roxo = Color(0xFF9C36B5)
private val VerdeOk = Color(0xFF1A7F37)
private val VermelhoErro = Color(0xFFC62828)
private val LaranjaAviso = Color(0xFFB26A00)

@Composable
fun TemaTocaZip(conteudo: @Composable () -> Unit) {
    val cores = if (isSystemInDarkTheme()) {
        darkColorScheme(primary = Color(0xFFFF8FB1), secondary = Color(0xFFE0A3F0))
    } else {
        lightColorScheme(
            primary = Rosa, onPrimary = Color.White, secondary = Roxo,
            primaryContainer = Color(0xFFFFD9E2), onPrimaryContainer = Color(0xFF3E001D),
        )
    }
    MaterialTheme(colorScheme = cores, content = conteudo)
}


/** Raiz: cuida de permissões, seletor de pasta e diálogos; desenha a tela. */
@Composable
fun Raiz(vm: TelaViewModel) {
    val ctx = LocalContext.current
    val fim by Motor.fim.collectAsStateWithLifecycle()

    val escolherPasta = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
        if (uri != null) vm.definirPasta(uri)
    }
    val pedirPermissoes = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions(),
    ) { vm.iniciar() } // sem a permissão de armazenamento, iniciar() mostra o motivo

    fun baixar() {
        val faltando = mutableListOf<String>()
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(ctx, Manifest.permission.POST_NOTIFICATIONS) !=
            PackageManager.PERMISSION_GRANTED
        ) faltando += Manifest.permission.POST_NOTIFICATIONS
        if (precisaPermissaoArmazenamento(ctx, vm.pastaUri)) faltando += Manifest.permission.WRITE_EXTERNAL_STORAGE
        if (faltando.isEmpty()) vm.iniciar() else pedirPermissoes.launch(faltando.toTypedArray())
    }

    // Changing the language recreates the whole screen with the new texts
    key(vm.idioma) {
        Tela(vm, aoEscolherPasta = { escolherPasta.launch(null) }, aoBaixar = ::baixar)

        vm.aviso?.let { a ->
            AlertDialog(
                onDismissRequest = { vm.aviso = null },
                confirmButton = { TextButton(onClick = { vm.aviso = null }) { Text(tr("ui.ok")) } },
                title = { Text(a.titulo) },
                text = { Text(a.texto) },
            )
        }

        val falha by Motor.relatorioFalha.collectAsStateWithLifecycle()
        falha?.let { relatorio -> DialogoFalha(relatorio, ctx) }

        vm.novaVersao?.let { nova -> DialogoNovaVersao(vm, nova, ctx) }

        when (val f = fim) {
            is Fim.Erro -> AlertDialog(
                onDismissRequest = Motor::consumirFim,
                confirmButton = { TextButton(onClick = Motor::consumirFim) { Text(tr("ui.ok")) } },
                title = { Text(tr("ui.failed.title")) },
                text = { Text(f.mensagem) },
            )
            is Fim.Sucesso -> if (f.resultado.cancelado) {
                LaunchedEffect(f) { Motor.consumirFim() }
            } else {
                DialogoConcluido(f.resultado, ctx)
            }
            null -> Unit
        }
    }
}

@Composable
private fun DialogoConcluido(r: Resultado, ctx: Context) {
    val titulo: String
    val texto: String
    when {
        r.individual -> {
            titulo = tr("ui.done_single.title")
            texto = tr("ui.done_single", "path" to "${r.ondeFoiSalvo}/${r.nomeFinal}")
        }
        r.falhas.isEmpty() -> {
            titulo = tr("ui.done.title")
            texto = tr("ui.done_all", "n" to r.baixadas.size, "path" to "${r.ondeFoiSalvo}/${r.nomeFinal}")
        }
        else -> {
            titulo = tr("ui.done_warn.title")
            val lista = r.falhas.take(8).joinToString("\n") { (t, m) -> "• ${t.take(60)} — $m" }
            val extra = if (r.falhas.size > 8) tr("ui.and_more", "n" to r.falhas.size - 8) else ""
            texto = tr(
                "ui.done_partial", "ok" to r.baixadas.size, "total" to r.total,
                "path" to "${r.ondeFoiSalvo}/${r.nomeFinal}", "bad" to r.falhas.size, "list" to lista, "more" to extra,
            )
        }
    }
    AlertDialog(
        onDismissRequest = Motor::consumirFim,
        title = { Text(titulo) },
        text = { Column(Modifier.verticalScroll(rememberScrollState())) { Text(texto) } },
        confirmButton = { TextButton(onClick = Motor::consumirFim) { Text(tr("ui.ok")) } },
        dismissButton = {
            val uri = r.uri
            if (uri != null) {
                Row {
                    TextButton(onClick = {
                        abrirComOutroApp(
                            ctx,
                            Intent(Intent.ACTION_SEND).setType(r.mime).putExtra(Intent.EXTRA_STREAM, uri),
                            tr("ui.share"),
                        )
                    }) { Text(tr("ui.share")) }
                    TextButton(onClick = {
                        abrirComOutroApp(ctx, Intent(Intent.ACTION_VIEW).setDataAndType(uri, r.mime), tr("ui.open_with"))
                    }) { Text(tr("ui.open")) }
                }
            }
        },
    )
}

/** "TocaZip X is available": downloads the APK for this phone and opens the installer. */
@Composable
private fun DialogoNovaVersao(vm: TelaViewModel, nova: com.tocazip.app.nucleo.NovaVersao, ctx: Context) {
    val progresso = vm.progressoAtualizacaoApp
    AlertDialog(
        onDismissRequest = vm::dispensarNovaVersao,
        title = { Text(tr("app_upd.title", "v" to nova.versao)) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                Text(tr("app_upd.msg", "atual" to com.tocazip.app.nucleo.Atualizador.versaoInstalada(ctx)))
                if (progresso != null) {
                    Spacer(Modifier.height(12.dp))
                    LinearProgressIndicator(progress = { progresso / 100f }, modifier = Modifier.fillMaxWidth())
                    Text(tr("app_upd.downloading", "pct" to progresso), style = MaterialTheme.typography.bodySmall)
                }
                if (nova.notas.isNotBlank()) {
                    Spacer(Modifier.height(12.dp))
                    Text(nova.notas, style = MaterialTheme.typography.bodySmall)
                }
            }
        },
        confirmButton = {
            TextButton(onClick = { vm.atualizarApp(ctx) }, enabled = progresso == null) {
                Text(tr("app_upd.install"))
            }
        },
        dismissButton = {
            TextButton(onClick = vm::dispensarNovaVersao, enabled = progresso == null) { Text(tr("app_upd.later")) }
        },
    )
}

/** Shown once after a crash: the error details, selectable and copyable. */
@Composable
private fun DialogoFalha(relatorio: String, ctx: Context) {
    val clipboard = LocalClipboardManager.current
    AlertDialog(
        onDismissRequest = Motor::consumirRelatorioFalha,
        title = { Text(tr("ui.crash.title")) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                Text(tr("ui.crash"))
                Spacer(Modifier.height(8.dp))
                SelectionContainer {
                    Text(relatorio.take(6000), fontFamily = FontFamily.Monospace, fontSize = 10.sp)
                }
            }
        },
        confirmButton = { TextButton(onClick = Motor::consumirRelatorioFalha) { Text(tr("ui.ok")) } },
        dismissButton = {
            TextButton(onClick = {
                clipboard.setText(androidx.compose.ui.text.AnnotatedString(relatorio))
                Toast.makeText(ctx, tr("ui.copied"), Toast.LENGTH_SHORT).show()
            }) { Text(tr("ui.copy")) }
        },
    )
}

private fun abrirComOutroApp(ctx: Context, intent: Intent, titulo: String) {
    intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    try {
        ctx.startActivity(Intent.createChooser(intent, titulo))
    } catch (e: ActivityNotFoundException) {
        Toast.makeText(ctx, tr("ui.no_app"), Toast.LENGTH_LONG).show()
    }
}

@Composable
private fun Tela(vm: TelaViewModel, aoEscolherPasta: () -> Unit, aoBaixar: () -> Unit) {
    val pronto by Motor.pronto.collectAsStateWithLifecycle()
    val erroInicio by Motor.erroInicio.collectAsStateWithLifecycle()
    val estado by Motor.estado.collectAsStateWithLifecycle()
    val versao by Motor.versaoYtdlp.collectAsStateWithLifecycle()
    val clipboard = LocalClipboardManager.current
    val rodando = estado.rodando
    val modoAtual: Modo = vm.modo
    val livre = !rodando

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("♪ TocaZip", fontWeight = FontWeight.Bold)
                        Text(tr("ui.subtitle"), style = MaterialTheme.typography.bodySmall)
                    }
                },
                actions = { SeletorIdioma(vm, livre) },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = Rosa, titleContentColor = Color.White,
                ),
            )
        },
    ) { margens ->
        Column(
            Modifier
                .padding(margens)
                .fillMaxSize()
                .imePadding()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (!pronto) {
                Card(Modifier.fillMaxWidth()) {
                    Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                        if (erroInicio == null) {
                            CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp)
                            Spacer(Modifier.width(12.dp))
                            Text(tr("ui.preparing"))
                        } else {
                            Text(erroInicio.orEmpty(), color = VermelhoErro)
                        }
                    }
                }
            }

            // ---------- modo ----------
            Text(tr("ui.download_label"), style = MaterialTheme.typography.labelLarge)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Modo.entries.forEach { m ->
                    FilterChip(
                        selected = vm.modo == m,
                        onClick = { vm.mudarModo(m) },
                        label = { Text(m.rotulo) },
                        enabled = livre,
                    )
                }
            }

            // ---------- link(s) ----------
            if (vm.modo == Modo.LINKS) {
                OutlinedTextField(
                    value = vm.textoLinks,
                    onValueChange = { vm.textoLinks = it },
                    label = { Text(modoAtual.texto("url")) },
                    minLines = 5,
                    maxLines = 10,
                    enabled = livre,
                    modifier = Modifier.fillMaxWidth(),
                )
                Row(verticalAlignment = Alignment.CenterVertically) {
                    val (validos, invalidos) = vm.contagem
                    Text(
                        when {
                            validos == 0 && invalidos == 0 -> ""
                            invalidos > 0 -> tr("ui.links_count_bad", "ok" to validos, "bad" to invalidos)
                            else -> tr("ui.links_count", "n" to validos)
                        },
                        color = if (invalidos > 0) VermelhoErro else Color.Unspecified,
                        style = MaterialTheme.typography.bodySmall,
                    )
                    Spacer(Modifier.weight(1f))
                    TextButton(onClick = { vm.colar(clipboard.getText()?.text.orEmpty()) }, enabled = livre) {
                        Text(tr("ui.paste"))
                    }
                    TextButton(onClick = { vm.textoLinks = "" }, enabled = livre) { Text(tr("ui.clear")) }
                }
            } else {
                OutlinedTextField(
                    value = vm.url,
                    onValueChange = { vm.url = it },
                    label = { Text(modoAtual.texto("url")) },
                    singleLine = true,
                    enabled = livre,
                    trailingIcon = {
                        TextButton(onClick = { vm.colar(clipboard.getText()?.text.orEmpty()) }, enabled = livre) {
                            Text(tr("ui.paste"))
                        }
                    },
                    modifier = Modifier.fillMaxWidth(),
                )
            }
            Text(modoAtual.texto("hint"), style = MaterialTheme.typography.bodySmall, color = Color.Gray)

            // ---------- nome do .zip ----------
            when (vm.modo) {
                Modo.PLAYLIST -> {
                    LinhaCheck(tr("ui.use_title"), vm.usarTitulo, livre, vm::mudarUsarTitulo)
                    OutlinedTextField(
                        value = if (vm.usarTitulo) "" else vm.nomePlaylist,
                        onValueChange = { vm.nomePlaylist = it },
                        label = { Text(tr("ui.zip_name")) },
                        placeholder = { if (vm.usarTitulo) Text(tr("ui.use_title_hint")) },
                        suffix = { Text(".zip") },
                        singleLine = true,
                        enabled = livre && !vm.usarTitulo,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
                Modo.LINKS -> OutlinedTextField(
                    value = vm.nomeLinks,
                    onValueChange = { vm.nomeLinks = it },
                    label = { Text(tr("ui.zip_name")) },
                    suffix = { Text(".zip") },
                    singleLine = true,
                    enabled = livre,
                    modifier = Modifier.fillMaxWidth(),
                )
                Modo.INDIVIDUAL -> Unit
            }

            // ---------- pasta ----------
            Column {
                Text(tr("ui.save_to"), style = MaterialTheme.typography.labelLarge)
                Text(vm.nomePasta, style = MaterialTheme.typography.bodyMedium)
                Row {
                    OutlinedButton(onClick = aoEscolherPasta, enabled = livre) { Text(tr("ui.choose_folder")) }
                    if (vm.pastaUri != null) {
                        Spacer(Modifier.width(8.dp))
                        TextButton(onClick = vm::usarPastaPadrao, enabled = livre) { Text(tr("ui.use_default")) }
                    }
                }
            }

            // ---------- opções ----------
            Card(Modifier.fillMaxWidth(), colors = CardDefaults.cardColors()) {
                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(tr("ui.options"), style = MaterialTheme.typography.titleSmall)
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Seletor(tr("ui.format"), vm.formato.rotulo, Formato.entries.map { it.rotulo }, livre) { escolhido ->
                            Formato.entries.firstOrNull { it.rotulo == escolhido }?.let(vm::mudarFormato)
                        }
                        Seletor(
                            tr("ui.quality"), rotuloQualidade(vm.qualidade), QUALIDADES.map(::rotuloQualidade),
                            livre && vm.formato.aceitaQualidade,
                        ) { escolhido ->
                            QUALIDADES.firstOrNull { rotuloQualidade(it) == escolhido }?.let(vm::mudarQualidade)
                        }
                        Seletor(
                            tr("ui.tuning"), rotuloAfinacao(vm.afinacao), AFINACOES.map(::rotuloAfinacao),
                            livre && vm.formato != Formato.ORIGINAL,
                        ) { escolhido ->
                            AFINACOES.firstOrNull { rotuloAfinacao(it) == escolhido }?.let(vm::mudarAfinacao)
                        }
                    }
                    Text(tr("ui.tuning_hint"), style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                    if (vm.modo != Modo.INDIVIDUAL) {
                        LinhaCheck(tr("ui.number"), vm.numerar, livre, vm::mudarNumerar)
                        LinhaCheck(tr("ui.keep"), vm.manter, livre, vm::mudarManter)
                    }
                    LinhaCheck(
                        tr("ui.auto_share"),
                        vm.baixarAoCompartilhar, true, vm::mudarBaixarAoCompartilhar,
                    )
                    LinhaCheck(tr("ui.check_versions"), vm.verificarVersoes, true, vm::mudarVerificarVersoes)
                }
            }

            // ---------- ações ----------
            if (rodando) {
                OutlinedButton(onClick = vm::cancelar, modifier = Modifier.fillMaxWidth()) { Text(tr("ui.cancel")) }
            } else {
                Button(onClick = aoBaixar, enabled = pronto, modifier = Modifier.fillMaxWidth().height(52.dp)) {
                    Text("⬇  ${modoAtual.texto("button")}", fontSize = 16.sp)
                }
            }

            // ---------- progresso ----------
            if (rodando || estado.total > 0) {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(estado.status, style = MaterialTheme.typography.bodyMedium)
                    Row {
                        Text(tr("ui.total"), style = MaterialTheme.typography.bodySmall)
                        Spacer(Modifier.weight(1f))
                        Text("${estado.feito}/${estado.total}", style = MaterialTheme.typography.bodySmall)
                    }
                    LinearProgressIndicator(
                        progress = { if (estado.total > 0) estado.feito.toFloat() / estado.total else 0f },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Row {
                        Text(tr("ui.current"), style = MaterialTheme.typography.bodySmall)
                        Spacer(Modifier.weight(1f))
                        Text(estado.textoItem, style = MaterialTheme.typography.bodySmall)
                    }
                    LinearProgressIndicator(
                        progress = { estado.pctItem / 100f },
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            }

            // ---------- registro ----------
            Registro()

            TextButton(onClick = vm::atualizarYtdlp, enabled = pronto && livre && !vm.atualizando) {
                Text(if (vm.atualizando) tr("ui.updating") else tr("ui.update", "v" to Motor.rotuloVersao(versao)))
            }
        }
    }
}

@Composable
private fun Registro() {
    val linhas by Motor.log.collectAsStateWithLifecycle()
    val estadoLista = rememberLazyListState()
    LaunchedEffect(linhas.size) {
        if (linhas.isNotEmpty()) estadoLista.scrollToItem(linhas.size - 1)
    }
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(8.dp)) {
            Text(tr("ui.log"), style = MaterialTheme.typography.titleSmall)
            Box(Modifier.fillMaxWidth().height(220.dp)) {
                SelectionContainer {
                    LazyColumn(state = estadoLista) {
                        items(linhas) { l ->
                            Text(
                                l.texto,
                                fontFamily = FontFamily.Monospace,
                                fontSize = 11.sp,
                                color = when (l.nivel) {
                                    NivelLog.OK -> VerdeOk
                                    NivelLog.ERRO -> VermelhoErro
                                    NivelLog.AVISO -> LaranjaAviso
                                    NivelLog.INFO -> MaterialTheme.colorScheme.onSurface
                                },
                            )
                        }
                    }
                }
            }
        }
    }
}

/** Language picker in the top bar (shows "EN" / "PT"). */
@Composable
private fun SeletorIdioma(vm: TelaViewModel, habilitado: Boolean) {
    var aberto by remember { mutableStateOf(false) }
    Box {
        TextButton(onClick = { aberto = true }, enabled = habilitado) {
            Text(vm.idioma.uppercase(), color = Color.White, fontWeight = FontWeight.Bold)
            Icon(Icons.Filled.ArrowDropDown, contentDescription = tr("ui.language"), tint = Color.White)
        }
        DropdownMenu(expanded = aberto, onDismissRequest = { aberto = false }) {
            I18n.IDIOMAS.forEach { (codigo, nome) ->
                DropdownMenuItem(
                    text = { Text(nome) },
                    onClick = { aberto = false; vm.mudarIdioma(codigo) },
                )
            }
        }
    }
}

@Composable
private fun LinhaCheck(texto: String, marcado: Boolean, habilitado: Boolean, aoMudar: (Boolean) -> Unit) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Checkbox(checked = marcado, onCheckedChange = aoMudar, enabled = habilitado)
        Text(texto, style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
private fun Seletor(
    rotulo: String,
    valor: String,
    opcoes: List<String>,
    habilitado: Boolean,
    aoEscolher: (String) -> Unit,
) {
    var aberto by remember { mutableStateOf(false) }
    Column {
        Text(rotulo, style = MaterialTheme.typography.labelMedium)
        Box {
            OutlinedButton(onClick = { aberto = true }, enabled = habilitado) {
                Text(valor)
                Icon(Icons.Filled.ArrowDropDown, contentDescription = null)
            }
            DropdownMenu(expanded = aberto, onDismissRequest = { aberto = false }) {
                opcoes.forEach { opcao ->
                    DropdownMenuItem(text = { Text(opcao) }, onClick = { aberto = false; aoEscolher(opcao) })
                }
            }
        }
    }
}
