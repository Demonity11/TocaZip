package com.tocazip.app.nucleo

import android.content.Context

/** Last choices of the user (same as tocazip_config.json on desktop). */
class Preferencias(ctx: Context) {
    private val sp = ctx.getSharedPreferences("tocazip", Context.MODE_PRIVATE)

    var modo: Modo
        get() = runCatching { Modo.valueOf(sp.getString("modo", null)!!) }.getOrDefault(Modo.PLAYLIST)
        set(v) = sp.edit().putString("modo", v.name).apply()

    var formato: Formato
        get() = runCatching { Formato.valueOf(sp.getString("formato", null)!!) }.getOrDefault(Formato.MP3)
        set(v) = sp.edit().putString("formato", v.name).apply()

    /** kbps ("192"); 1.0 saved the Portuguese label, so keep only the number. */
    var qualidade: String
        get() = sp.getString("qualidade", null)?.let { Regex("\\d+").find(it)?.value }
            ?.takeIf { it in QUALIDADES } ?: QUALIDADE_PADRAO
        set(v) = sp.edit().putString("qualidade", v).apply()

    var idioma: String
        get() = sp.getString("idioma", null) ?: I18n.detectar()
        set(v) = sp.edit().putString("idioma", v).apply()

    var numerar: Boolean
        get() = sp.getBoolean("numerar", true)
        set(v) = sp.edit().putBoolean("numerar", v).apply()

    var manter: Boolean
        get() = sp.getBoolean("manter", false)
        set(v) = sp.edit().putBoolean("manter", v).apply()

    var usarTitulo: Boolean
        get() = sp.getBoolean("usar_titulo", true)
        set(v) = sp.edit().putBoolean("usar_titulo", v).apply()

    var nomeLinks: String
        get() = sp.getString("nome_links", null)?.takeIf { it.isNotBlank() } ?: "minhas_musicas"
        set(v) = sp.edit().putString("nome_links", v).apply()

    var pastaUri: String?
        get() = sp.getString("pasta_uri", null)
        set(v) = sp.edit().putString("pasta_uri", v).apply()

    /** Last successful yt-dlp update check (epoch millis). */
    var ultimaAtualizacao: Long
        get() = sp.getLong("ultima_atualizacao", 0L)
        set(v) = sp.edit().putLong("ultima_atualizacao", v).apply()

    var afinacao: Int
        get() = sp.getInt("afinacao", AFINACAO_PADRAO).takeIf { it in AFINACOES } ?: AFINACAO_PADRAO
        set(v) = sp.edit().putInt("afinacao", v).apply()

    var verificarVersoes: Boolean
        get() = sp.getBoolean("verificar_versoes", true)
        set(v) = sp.edit().putBoolean("verificar_versoes", v).apply()

    var baixarAoCompartilhar: Boolean
        get() = sp.getBoolean("baixar_ao_compartilhar", false)
        set(v) = sp.edit().putBoolean("baixar_ao_compartilhar", v).apply()
}
