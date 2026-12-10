"""Smoke test of the Tkinter window: builds every mode in both languages.
Skipped when Tkinter or a display is not available (CI runs it under xvfb)."""
import pytest

tk = pytest.importorskip("tkinter")

import i18n  # noqa: E402
import nucleo as n  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(n, "ARQUIVO_CONFIG", str(tmp_path / "config.json"))
    monkeypatch.setattr(n, "verificar_nova_versao", lambda *a, **k: None)  # no network in tests
    import tocazip
    try:
        janela = tocazip.App()
    except tk.TclError as e:
        pytest.skip(f"no display: {e}")
    janela.withdraw()
    yield janela
    janela.destroy()


def test_tuning_follows_the_format(app):
    import nucleo as n
    app.var_afinacao.set(n.rotulo_afinacao(432))
    app._afinacao_escolhida()
    assert app.afinacao == 432
    app.var_formato.set(n.rotulo_formato("original"))
    app._formato_escolhido()
    assert str(app.cmb_afinacao.cget("state")) == "disabled"
    app.var_formato.set(n.rotulo_formato("mp3"))
    app._formato_escolhido()
    assert str(app.cmb_afinacao.cget("state")) == "readonly"


def test_every_mode_in_both_languages(app):
    import tocazip
    for nome_idioma in ("English", "Português", "English"):
        app.var_idioma.set(nome_idioma)
        app._trocar_idioma()
        for modo in tocazip.MODOS:
            app.var_modo.set(modo)
            app._aplicar_modo()
            app.update_idletasks()
            assert app.btn_baixar.cget("text") == tocazip.tm(modo, "button")
    assert i18n.get_language() == "en"


def test_typed_text_survives_a_language_change(app):
    import tocazip
    app.var_modo.set(n.MODO_LINKS)
    app._aplicar_modo()
    app.txt_links.insert("1.0", "https://youtu.be/aaaaaaaaaaa")
    app.var_nome.set("my_mix")
    app.var_idioma.set("Português" if i18n.get_language() == "en" else "English")
    app._trocar_idioma()
    assert app._texto_links().strip() == "https://youtu.be/aaaaaaaaaaa"
    assert app.var_nome.get() == "my_mix"
    assert app.var_contagem.get() == i18n.t("form.links_count", n=1)
    assert app.var_modo.get() == n.MODO_LINKS == app._modo_atual
    assert tocazip.MODOS
