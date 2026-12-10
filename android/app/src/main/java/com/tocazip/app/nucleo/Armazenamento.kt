package com.tocazip.app.nucleo

import android.Manifest
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.media.MediaScannerConnection
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import androidx.annotation.RequiresApi
import androidx.core.content.ContextCompat
import androidx.documentfile.provider.DocumentFile
import java.io.File
import java.io.FileOutputStream
import java.io.OutputStream

/*
 * Onde os arquivos são salvos. No Android não dá para gravar em qualquer pasta:
 *  - Padrão: Download/TocaZip (via MediaStore no Android 10+, ou caminho direto
 *    no Android 7–9). Aparece no app "Arquivos" e nos players de música.
 *  - Ou uma pasta escolhida pelo usuário no seletor do sistema (SAF).
 */

const val PASTA_PADRAO = "Download/TocaZip"

/** Arquivo sendo gravado no destino. Chame concluir() ou descartar(). */
class Saida(
    val stream: OutputStream,
    val nomeFinal: String,
    val uri: Uri?,
    private val aoConcluir: () -> Unit,
    private val aoDescartar: () -> Unit,
) {
    fun concluir() {
        runCatching { stream.close() }
        aoConcluir()
    }

    fun descartar() {
        runCatching { stream.close() }
        runCatching { aoDescartar() }
    }
}

interface Destino {
    val descricao: String
    fun existe(nome: String): Boolean
    fun criar(nome: String, mime: String): Saida
    fun subpasta(nome: String): Destino

    /** musica.mp3 -> musica (2).mp3 se já existir: nunca sobrescreve nada. */
    fun nomeLivre(nome: String): String {
        val base = nome.substringBeforeLast('.', nome)
        val ext = if ('.' in nome) "." + nome.substringAfterLast('.') else ""
        var candidato = nome
        var i = 2
        while (existe(candidato)) candidato = "$base ($i)$ext".also { i++ }
        return candidato
    }
}

fun mimeDe(nome: String): String = when (nome.substringAfterLast('.', "").lowercase()) {
    "mp3" -> "audio/mpeg"
    "m4a", "mp4" -> "audio/mp4"
    "opus", "ogg" -> "audio/ogg"
    "flac" -> "audio/flac"
    "wav" -> "audio/wav"
    "webm" -> "audio/webm"
    "zip" -> "application/zip"
    else -> "application/octet-stream"
}

/** Android 10+: Download/TocaZip pelo MediaStore (não exige permissão). */
@RequiresApi(Build.VERSION_CODES.Q)
class DestinoDownloads(
    private val ctx: Context,
    private val relativo: String = Environment.DIRECTORY_DOWNLOADS + "/TocaZip",
) : Destino {
    private val colecao = MediaStore.Downloads.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY)
    override val descricao = relativo

    override fun existe(nome: String): Boolean {
        val cursor = ctx.contentResolver.query(
            colecao,
            arrayOf(MediaStore.MediaColumns._ID),
            "${MediaStore.MediaColumns.DISPLAY_NAME}=? AND ${MediaStore.MediaColumns.RELATIVE_PATH}=?",
            arrayOf(nome, "$relativo/"),
            null,
        ) ?: return false
        return cursor.use { it.count > 0 }
    }

    override fun criar(nome: String, mime: String): Saida {
        val resolver = ctx.contentResolver
        val valores = ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, nome)
            put(MediaStore.MediaColumns.MIME_TYPE, mime)
            put(MediaStore.MediaColumns.RELATIVE_PATH, relativo)
            put(MediaStore.MediaColumns.IS_PENDING, 1)
        }
        val uri = resolver.insert(colecao, valores)
            ?: throw ErroValidacao(tr("sto.create_failed", "name" to nome, "where" to descricao))
        val stream = try {
            resolver.openOutputStream(uri)
        } catch (e: Exception) {
            null
        } ?: run {
            resolver.delete(uri, null, null)
            throw ErroValidacao(tr("sto.write_failed", "name" to nome, "where" to descricao))
        }
        // O sistema pode ter renomeado (ex.: arquivo de outro app com o mesmo nome)
        val nomeFinal = resolver.query(uri, arrayOf(MediaStore.MediaColumns.DISPLAY_NAME), null, null, null)
            ?.use { c -> if (c.moveToFirst()) c.getString(0) else null } ?: nome
        return Saida(
            stream, nomeFinal, uri,
            aoConcluir = {
                resolver.update(uri, ContentValues().apply { put(MediaStore.MediaColumns.IS_PENDING, 0) }, null, null)
            },
            aoDescartar = { resolver.delete(uri, null, null) },
        )
    }

    override fun subpasta(nome: String): Destino = DestinoDownloads(ctx, "$relativo/$nome")
}

/** Android 7–9: caminho direto em Download/TocaZip (exige permissão de armazenamento). */
class DestinoArquivo(private val ctx: Context, private val pasta: File) : Destino {
    override val descricao: String = pasta.absolutePath

    override fun existe(nome: String) = File(pasta, nome).exists()

    override fun criar(nome: String, mime: String): Saida {
        val arquivo = File(pasta, nome)
        val stream = try {
            FileOutputStream(arquivo)
        } catch (e: Exception) {
            throw ErroValidacao(tr("sto.write_failed", "name" to nome, "where" to descricao))
        }
        return Saida(
            stream, nome, null,
            aoConcluir = { MediaScannerConnection.scanFile(ctx, arrayOf(arquivo.absolutePath), null, null) },
            aoDescartar = { arquivo.delete() },
        )
    }

    override fun subpasta(nome: String): Destino {
        val sub = File(pasta, nome)
        if (!sub.isDirectory && !sub.mkdirs()) throw ErroValidacao(tr("sto.mkdir_failed", "name" to nome))
        return DestinoArquivo(ctx, sub)
    }
}

/** Pasta escolhida pelo usuário no seletor do sistema. */
class DestinoPasta(private val ctx: Context, private val raiz: DocumentFile) : Destino {
    override val descricao: String = raiz.name ?: tr("sto.chosen")

    override fun existe(nome: String) = raiz.findFile(nome) != null

    override fun criar(nome: String, mime: String): Saida {
        // "octet-stream" evita que o sistema acrescente outra extensão ao nome
        val doc = raiz.createFile("application/octet-stream", nome)
            ?: throw ErroValidacao(tr("sto.create_failed", "name" to nome, "where" to descricao))
        val stream = try {
            ctx.contentResolver.openOutputStream(doc.uri)
        } catch (e: Exception) {
            null
        } ?: run {
            doc.delete()
            throw ErroValidacao(tr("sto.write_failed", "name" to nome, "where" to descricao))
        }
        return Saida(stream, doc.name ?: nome, doc.uri, aoConcluir = {}, aoDescartar = { doc.delete() })
    }

    override fun subpasta(nome: String): Destino {
        val existente = raiz.findFile(nome)
        val sub = when {
            existente?.isDirectory == true -> existente
            existente != null -> throw ErroValidacao(tr("sto.blocking_file", "name" to nome))
            else -> raiz.createDirectory(nome)
                ?: throw ErroValidacao(tr("sto.mkdir_failed", "name" to nome))
        }
        return DestinoPasta(ctx, sub)
    }
}

fun precisaPermissaoArmazenamento(ctx: Context, pastaUri: String?): Boolean =
    pastaUri == null && Build.VERSION.SDK_INT < Build.VERSION_CODES.Q &&
        ContextCompat.checkSelfPermission(ctx, Manifest.permission.WRITE_EXTERNAL_STORAGE) !=
        PackageManager.PERMISSION_GRANTED

/** Equivalente ao validar_diretorio() do PC: confere se dá para gravar. */
fun criarDestino(ctx: Context, pastaUri: String?): Destino {
    if (pastaUri != null) {
        val uri = Uri.parse(pastaUri)
        val temPermissao = ctx.contentResolver.persistedUriPermissions.any { it.uri == uri && it.isWritePermission }
        val doc = DocumentFile.fromTreeUri(ctx, uri)
        if (!temPermissao || doc == null || !doc.exists() || !doc.canWrite()) {
            throw ErroValidacao(tr("sto.lost_access", "path" to PASTA_PADRAO))
        }
        return DestinoPasta(ctx, doc)
    }
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) return DestinoDownloads(ctx)

    if (precisaPermissaoArmazenamento(ctx, null)) {
        throw ErroValidacao(tr("sto.no_permission", "path" to PASTA_PADRAO))
    }
    @Suppress("DEPRECATION")
    val pasta = File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), "TocaZip")
    if (!pasta.isDirectory && !pasta.mkdirs()) {
        throw ErroValidacao(tr("sto.mkdir_failed", "name" to pasta.absolutePath))
    }
    return DestinoArquivo(ctx, pasta)
}

/** Guarda a permissão da pasta escolhida para valer depois de reiniciar o celular. */
fun guardarPermissaoPasta(ctx: Context, uri: Uri) {
    ctx.contentResolver.takePersistableUriPermission(
        uri, Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION,
    )
}

fun nomeDaPasta(ctx: Context, pastaUri: String?): String =
    if (pastaUri == null) tr("sto.default", "path" to PASTA_PADRAO)
    else DocumentFile.fromTreeUri(ctx, Uri.parse(pastaUri))?.name ?: tr("sto.chosen")
