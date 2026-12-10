import os
import zipfile

import nucleo as n


def rodar(cfg):
    logs = []
    res = n.Baixador(cfg, n.Eventos(log=lambda m, nivel="info": logs.append(m))).executar()
    return res, logs


def test_playlist_to_zip_with_automatic_name(tmp_path):
    res, logs = rodar(n.Configuracao(url="u", nome_zip=None, pasta_destino=str(tmp_path),
                                     formato="mp3", manter_arquivos=True))
    assert res.total == 4 and res.baixadas == ["Song A", "Song C/x"]
    assert [m for _, m in res.falhas] == [n.t("dl.private"), n.t("err.403")]
    assert os.path.basename(res.caminho_zip) == "Rock - 80s-90s.zip"
    assert zipfile.ZipFile(res.caminho_zip).namelist() == ["01 - Song A.mp3", "03 - Song C_x.mp3"]
    assert sorted(os.listdir(tmp_path)) == ["Rock - 80s-90s", "Rock - 80s-90s.zip"]

    # Second run: never overwrites, adds (2)
    res2, _ = rodar(n.Configuracao(url="u", nome_zip=None, pasta_destino=str(tmp_path), formato="mp3"))
    assert os.path.basename(res2.caminho_zip) == "Rock - 80s-90s (2).zip"


def test_multiple_links(tmp_path):
    links = n.validar_links("https://youtu.be/aaaaaaaaaaa\n"
                            "https://www.youtube.com/playlist?list=PLsecondxxxxxxxx\n"
                            "https://www.youtube.com/playlist?list=PLbrokenxxxxxxxx\n"
                            "https://youtu.be/ddddddddddd")
    res, logs = rodar(n.Configuracao(url="", nome_zip="mix.zip", pasta_destino=str(tmp_path),
                                     formato="mp3", modo=n.MODO_LINKS, links=links))
    assert res.baixadas == ["Song A", "Song E"]
    assert len(res.falhas) == 2  # broken playlist + 403
    assert any(n.t("dl.duplicate", title="Song A") == l for l in logs)
    assert zipfile.ZipFile(res.caminho_zip).namelist() == ["01 - Song A.mp3", "02 - Song E.mp3"]


def test_single_song_goes_straight_to_the_folder(tmp_path):
    cfg = n.Configuracao(url="https://www.youtube.com/watch?v=eeeeeeeeeee", nome_zip=None,
                         pasta_destino=str(tmp_path), formato="mp3", modo=n.MODO_INDIVIDUAL)
    r1, _ = rodar(cfg)
    r2, _ = rodar(cfg)
    assert [os.path.basename(p) for p in r1.arquivos + r2.arquivos] == ["Song E.mp3", "Song E (2).mp3"]
    assert sorted(os.listdir(tmp_path)) == ["Song E (2).mp3", "Song E.mp3"]


def test_cancel_leaves_nothing_behind(tmp_path):
    b = n.Baixador(n.Configuracao("u", "s.zip", str(tmp_path), "mp3"), n.Eventos())
    b.cancelar()
    assert b.executar().cancelado
    assert os.listdir(tmp_path) == []
