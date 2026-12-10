package com.tocazip.app

import android.app.Application
import com.tocazip.app.nucleo.I18n
import com.tocazip.app.nucleo.Motor
import com.tocazip.app.nucleo.Preferencias

class TocaZipApp : Application() {
    override fun onCreate() {
        super.onCreate()
        Motor.instalarCapturaDeFalhas(this)
        I18n.idioma = Preferencias(this).idioma
        Motor.iniciar(this)
    }
}
