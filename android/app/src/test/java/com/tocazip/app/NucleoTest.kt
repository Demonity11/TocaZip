package com.tocazip.app

import com.tocazip.app.nucleo.AFINACAO_PADRAO
import com.tocazip.app.nucleo.Atualizador
import com.tocazip.app.nucleo.ErroValidacao
import com.tocazip.app.nucleo.filtroAfinacao
import com.tocazip.app.nucleo.I18n
import com.tocazip.app.nucleo.Link
import com.tocazip.app.nucleo.Modo
import com.tocazip.app.nucleo.TipoLink
import com.tocazip.app.nucleo.contarLinks
import com.tocazip.app.nucleo.interpretarCompartilhado
import com.tocazip.app.nucleo.nomeZipDaPlaylist
import com.tocazip.app.nucleo.traduzirErro
import com.tocazip.app.nucleo.tr
import com.tocazip.app.nucleo.validarLinks
import com.tocazip.app.nucleo.validarNomeZip
import com.tocazip.app.nucleo.validarUrlPlaylist
import com.tocazip.app.nucleo.validarUrlVideo
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.io.File

class NucleoTest {
    @Before fun portugues() { I18n.idioma = "pt" }
    @After fun restaurar() { I18n.idioma = "pt" }

    private fun erro(bloco: () -> Any?): String = try {
        bloco(); throw AssertionError("esperava ErroValidacao")
    } catch (e: ErroValidacao) { e.message.orEmpty() }

    @Test fun playlistUrlIsNormalized() {
        val esperado = "https://www.youtube.com/playlist?list=PLx0sYbCqOb8TBPRdmBHs5Iftvv9TPboYG"
        assertEquals(esperado, validarUrlPlaylist("youtube.com/playlist?list=PLx0sYbCqOb8TBPRdmBHs5Iftvv9TPboYG"))
        assertEquals(esperado, validarUrlPlaylist("https://music.youtube.com/watch?v=abc&list=PLx0sYbCqOb8TBPRdmBHs5Iftvv9TPboYG"))
        assertTrue("Mix" in erro { validarUrlPlaylist("https://youtube.com/watch?v=abc&list=RDabcdefghijkl") })
        assertTrue("pessoais" in erro { validarUrlPlaylist("https://youtube.com/playlist?list=WL") })
    }

    @Test fun videoLinks() {
        for (u in listOf(
            "https://youtu.be/aaaaaaaaaaa?si=xyz", "youtube.com/shorts/aaaaaaaaaaa",
            "https://www.youtube.com/embed/aaaaaaaaaaa", "https://m.youtube.com/watch?feature=share&v=aaaaaaaaaaa",
        )) assertEquals("https://www.youtube.com/watch?v=aaaaaaaaaaa", validarUrlVideo(u))
        assertTrue("playlist" in erro { validarUrlVideo("https://www.youtube.com/playlist?list=PLx0sYbCqOb8TBPRdmBHs5Iftvv9TPboYG") })
    }

    @Test fun multipleLinksDedup() {
        val texto = "https://youtu.be/aaaaaaaaaaa\nhttps://www.youtube.com/watch?v=aaaaaaaaaaa&t=30s , " +
            "https://www.youtube.com/playlist?list=PLsecondxxxxxxxx"
        assertEquals(
            listOf(
                Link(TipoLink.VIDEO, "https://www.youtube.com/watch?v=aaaaaaaaaaa"),
                Link(TipoLink.PLAYLIST, "https://www.youtube.com/playlist?list=PLsecondxxxxxxxx"),
            ),
            validarLinks(texto),
        )
        assertEquals(2 to 1, contarLinks("$texto\nlixo"))
    }

    @Test fun zipNames() {
        assertEquals("Rock 80s.zip", validarNomeZip("Rock 80s.zip"))
        assertTrue("reservado" in erro { validarNomeZip("CON") })
        assertEquals("AC-DC - Best Of.zip", nomeZipDaPlaylist("AC/DC: Best Of"))
        assertEquals("playlist.zip", nomeZipDaPlaylist("???"))
    }

    @Test fun sharedText() {
        assertEquals(Modo.INDIVIDUAL, interpretarCompartilhado("Olha: https://youtu.be/aaaaaaaaaaa?si=Q")?.first)
        assertEquals(Modo.LINKS, interpretarCompartilhado("https://youtu.be/aaaaaaaaaaa https://youtu.be/bbbbbbbbbbb")?.first)
        assertEquals(null, interpretarCompartilhado("sem link"))
    }

    @Test fun errorsFollowTheLanguage() {
        val bruto = "WARNING: x\nERROR: [youtube] abcdefghijk: HTTP Error 403: Forbidden"
        assertEquals(tr("err.403"), traduzirErro(bruto))
        I18n.idioma = "en"
        assertTrue(traduzirErro(bruto).startsWith("YouTube refused"))
        assertTrue("is not from YouTube" in erro { validarUrlPlaylist("https://vimeo.com/x") })
    }

    @Test fun languagesHaveTheSameKeysAndPlaceholders() {
        val en = I18n.TEXTOS.getValue("en")
        val campos = Regex("\\{(\\w+)\\}")
        for ((idioma, textos) in I18n.TEXTOS) {
            assertEquals("chaves de $idioma", en.keys, textos.keys)
            for ((chave, texto) in textos) {
                assertEquals("$idioma/$chave", campos.findAll(en.getValue(chave)).map { it.value }.toSet(),
                    campos.findAll(texto).map { it.value }.toSet())
            }
        }
    }

    @Test fun everyKeyUsedInTheCodeExists() {
        val usadas = mutableSetOf<String>()
        File("src/main/java").walkTopDown().filter { it.extension == "kt" }.forEach { arq ->
            Regex("""\btr\(\s*"([a-z0-9_.]+)"""").findAll(arq.readText()).forEach { usadas += it.groupValues[1] }
        }
        // keys built dynamically
        listOf("playlist", "single", "links").forEach { m ->
            usadas += "mode.$m"; listOf("url", "hint", "button").forEach { usadas += "ui.$m.$it" }
        }
        listOf("320", "256", "192", "128").forEach { usadas += "q.$it" }
        val faltando = usadas - I18n.TEXTOS.getValue("en").keys
        assertTrue("chaves usadas mas não definidas: $faltando", faltando.isEmpty())
    }

    @Test fun tuningFilterKeepsSpeed() {
        assertNull(filtroAfinacao(AFINACAO_PADRAO))
        val filtro = filtroAfinacao(432)!!
        // Same output as desktop/nucleo.py (both builds must sound the same)
        assertEquals("aresample=48000,asetrate=47127,aresample=48000,atempo=1.018524", filtro)
        val taxa = Regex("asetrate=(\\d+)").find(filtro)!!.groupValues[1].toDouble()
        val tempo = Regex("atempo=([\\d.]+)").find(filtro)!!.groupValues[1].toDouble()
        assertTrue(kotlin.math.abs(taxa / 48000 * tempo - 1) < 1e-5)
    }

    @Test fun versionComparison() {
        assertTrue(Atualizador.maisNova("v1.1.0", "1.0.1"))
        assertTrue(Atualizador.maisNova("v1.10.0", "1.9.9"))
        assertFalse(Atualizador.maisNova("v1.0.1", "1.0.1"))
        assertFalse(Atualizador.maisNova("v1.0.0", "1.0.1"))
        assertFalse(Atualizador.maisNova("", "1.0.0"))
    }

    @Test fun picksTheApkForThisPhone() {
        val assets = listOf(
            "TocaZip-1.1.0-windows-x64.zip" to "w",
            "TocaZip-1.1.0-android-armeabi-v7a.apk" to "v7",
            "TocaZip-1.1.0-android-arm64-v8a.apk" to "v8",
            "TocaZip-1.1.0-android-universal.apk" to "uni",
        )
        assertEquals("v8", Atualizador.escolherApk(assets, listOf("arm64-v8a", "armeabi-v7a")))
        assertEquals("v7", Atualizador.escolherApk(assets, listOf("armeabi-v7a")))
        assertEquals("uni", Atualizador.escolherApk(assets, listOf("riscv64")))
        assertNull(Atualizador.escolherApk(assets.take(1), listOf("arm64-v8a")))
    }
}
