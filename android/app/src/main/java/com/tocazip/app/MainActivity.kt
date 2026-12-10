package com.tocazip.app

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import com.tocazip.app.ui.Raiz
import com.tocazip.app.ui.TelaViewModel
import com.tocazip.app.ui.TemaTocaZip

class MainActivity : ComponentActivity() {
    private val vm: TelaViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Só trata o link na primeira abertura (não de novo ao girar a tela)
        if (savedInstanceState == null) tratarCompartilhamento(intent)
        setContent {
            TemaTocaZip { Raiz(vm) }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        tratarCompartilhamento(intent)
    }

    /** Recebe o link do "Compartilhar" do app do YouTube, navegador etc. */
    private fun tratarCompartilhamento(intent: Intent?) {
        if (intent?.action != Intent.ACTION_SEND) return
        val texto = intent.getStringExtra(Intent.EXTRA_TEXT) ?: return
        vm.receberCompartilhado(texto)
        intent.action = null // evita reprocessar
    }
}
