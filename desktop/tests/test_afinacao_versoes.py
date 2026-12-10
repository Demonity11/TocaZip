import io
import json
import re

import nucleo as n


def opcoes(formato, afinacao):
    cfg = n.Configuracao(url="u", nome_zip=None, pasta_destino=".", formato=formato, afinacao=afinacao)
    return n.Baixador(cfg, n.Eventos())._opcoes_download(".", "")


def test_standard_tuning_changes_nothing():
    assert n.filtro_afinacao(440) is None
    o = opcoes("mp3", 440)
    assert "postprocessor_args" not in o
    assert o["format"] == "bestaudio/best"


def test_filter_keeps_speed_and_changes_pitch():
    filtro = n.filtro_afinacao(432)
    taxa = int(re.search(r"asetrate=(\d+)", filtro).group(1))
    tempo = float(re.search(r"atempo=([\d.]+)", filtro).group(1))
    assert taxa == round(48000 * 432 / 440)        # pitch ratio 432/440
    assert abs(taxa / 48000 * tempo - 1) < 1e-5    # speed back to 100 %
    assert n.filtro_afinacao(444).count("aresample=48000") == 2


def test_tuning_is_passed_to_ffmpeg():
    o = opcoes("mp3", 432)
    assert o["postprocessor_args"] == {"extractaudio": ["-af", n.filtro_afinacao(432)]}


def test_tuning_avoids_stream_copy_for_m4a_and_opus():
    # With the same codec yt-dlp would copy the audio and ignore/fail the filter
    assert opcoes("m4a", 432)["format"].startswith("bestaudio[acodec^=opus]")
    assert opcoes("opus", 432)["format"].startswith("bestaudio[ext=m4a]")
    assert opcoes("m4a", 440)["format"].startswith("bestaudio[ext=m4a]")


def test_original_format_is_never_filtered():
    assert "postprocessor_args" not in opcoes("original", 432)


def test_version_comparison():
    assert n.versao_mais_nova("v1.1.0", "1.0.1")
    assert n.versao_mais_nova("1.10.0", "1.9.9")
    assert not n.versao_mais_nova("v1.0.1", "1.0.1")
    assert not n.versao_mais_nova("v1.0.0", "1.0.1")
    assert not n.versao_mais_nova("", "1.0.0")


def test_release_check(monkeypatch):
    resposta = {"tag_name": "v9.9.9", "html_url": "https://x/rel", "body": "notes", "draft": False,
                "prerelease": False}

    def falso_urlopen(req, timeout=0):
        assert "api.github.com/repos/Demonity11/TocaZip/releases/latest" in req.full_url
        return io.BytesIO(json.dumps(resposta).encode())

    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", falso_urlopen)
    assert n.verificar_nova_versao("1.0.1") == {"versao": "9.9.9", "url": "https://x/rel", "notas": "notes"}
    assert n.verificar_nova_versao("9.9.9") is None
    assert n.verificar_nova_versao("dev") is None

    def sem_rede(req, timeout=0):
        raise OSError("offline")
    monkeypatch.setattr(urllib.request, "urlopen", sem_rede)
    assert n.verificar_nova_versao("1.0.1") is None
