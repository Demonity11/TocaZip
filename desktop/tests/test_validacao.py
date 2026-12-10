import pytest

import i18n
import nucleo as n


def erro(funcao, *args):
    with pytest.raises(n.ErroValidacao) as e:
        funcao(*args)
    return str(e.value)


def test_playlist_url_is_normalized():
    esperado = "https://www.youtube.com/playlist?list=PLx0sYbCqOb8TBPRdmBHs5Iftvv9TPboYG"
    assert n.validar_url("youtube.com/playlist?list=PLx0sYbCqOb8TBPRdmBHs5Iftvv9TPboYG") == esperado
    assert n.validar_url("https://music.youtube.com/watch?v=abc&list=PLx0sYbCqOb8TBPRdmBHs5Iftvv9TPboYG") == esperado


@pytest.mark.parametrize("url, trecho", [
    ("", "Cole a URL"),
    ("https://vimeo.com/x", "não é do YouTube"),
    ("https://youtube.com/watch?v=abc", "não contém uma playlist"),
    ("https://youtube.com/watch?v=abc&list=RDabcdefghijkl", "Mix"),
    ("https://youtube.com/playlist?list=WL", "pessoais"),
])
def test_invalid_playlists(url, trecho):
    assert trecho in erro(n.validar_url, url)


@pytest.mark.parametrize("url", [
    "https://youtu.be/aaaaaaaaaaa?si=xyz",
    "youtube.com/shorts/aaaaaaaaaaa",
    "https://music.youtube.com/watch?v=aaaaaaaaaaa&list=PLx0sYbCqOb8TBPRdmBHs5Iftvv9TPboYG",
    "https://www.youtube.com/embed/aaaaaaaaaaa",
])
def test_video_links(url):
    assert n.validar_url_video(url) == "https://www.youtube.com/watch?v=aaaaaaaaaaa"


def test_video_link_errors():
    assert "playlist" in erro(n.validar_url_video, "https://www.youtube.com/playlist?list=PLx0sYbCqOb8TBPRdmBHs5Iftvv9TPboYG")
    assert "identificador" in erro(n.validar_url_video, "https://www.youtube.com/watch?v=curto")


def test_multiple_links_dedup_and_errors():
    texto = ("https://youtu.be/aaaaaaaaaaa\nhttps://www.youtube.com/watch?v=aaaaaaaaaaa&t=30s , "
             "https://www.youtube.com/playlist?list=PLsecondxxxxxxxx\n\n"
             "https://www.youtube.com/watch?v=ccccccccccc&list=PLsecondxxxxxxxx")
    assert n.validar_links(texto) == [
        ("video", "https://www.youtube.com/watch?v=aaaaaaaaaaa"),
        ("playlist", "https://www.youtube.com/playlist?list=PLsecondxxxxxxxx"),
        ("video", "https://www.youtube.com/watch?v=ccccccccccc"),
    ]
    assert n.contar_links(texto + "\nlixo https://vimeo.com/1") == (3, 2)
    msg = erro(n.validar_links, texto + "\nlixo")
    assert "Link 5 (lixo)" in msg


def test_zip_names():
    assert n.validar_nome_zip("Rock 80s.zip") == "Rock 80s.zip"
    assert "não permitidos" in erro(n.validar_nome_zip, "a/b")
    assert "reservado" in erro(n.validar_nome_zip, "CON")
    assert n.nome_zip_da_playlist("AC/DC: Best Of") == "AC-DC - Best Of.zip"
    assert n.nome_zip_da_playlist("???") == "playlist.zip"
    assert n.nome_zip_da_playlist("CON") == "_CON.zip"


def test_messages_follow_the_language():
    i18n.set_language("en")
    assert "is not from YouTube" in erro(n.validar_url, "https://vimeo.com/x")
    i18n.set_language("pt")
    assert "não é do YouTube" in erro(n.validar_url, "https://vimeo.com/x")


def test_error_translation_prefers_error_lines():
    assert n.traduzir_erro("WARNING: [youtube] No supported JavaScript runtime\n"
                           "ERROR: [youtube] abcdefghijk: Private video. Sign in") == n.t("err.private")
    assert n.traduzir_erro("ERROR: [youtube] abcdefghijk: HTTP Error 403: Forbidden") == n.t("err.403")
    assert n.traduzir_erro("ERROR: [youtube] abcdefghijk: something odd").endswith("something odd")
