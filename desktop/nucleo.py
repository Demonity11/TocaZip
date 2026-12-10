"""
TocaZip core: validation, error translation and the download + zip process.
Independent from the GUI, so it can be tested and reused on its own.
All user-facing text goes through i18n.t().
"""

from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
import threading
import zipfile
from dataclasses import dataclass, field
from typing import Callable
from urllib.parse import parse_qs, urlparse

from i18n import t

# --------------------------------------------------------------------------
# Formatos suportados
# --------------------------------------------------------------------------

# chave -> (codec do ffmpeg ou None, extensão final, precisa de ffmpeg?)
FORMATOS = {
    "mp3": ("mp3", "mp3", True),
    "m4a": ("m4a", "m4a", True),
    "opus": ("opus", "opus", True),
    "flac": ("flac", "flac", True),
    "wav": ("wav", "wav", True),
    "original": (None, None, False),
}

QUALIDADES = ["320", "256", "192", "128"]  # kbps
QUALIDADE_PADRAO = "192"


# Tuning: reference pitch of the note A4. 440 Hz is the standard (no change).
AFINACAO_PADRAO = 440
AFINACOES = [432, 435, 438, 440, 442, 444, 446]


def rotulo_afinacao(hz: int) -> str:
    return t("tune.default") if hz == AFINACAO_PADRAO else f"{hz} Hz"


def filtro_afinacao(hz: int) -> str | None:
    """ffmpeg audio filter that re-tunes the song from A=440 Hz to A=hz while
    keeping its speed: resample to a known rate, change the playback rate
    (pitch AND speed), then undo the speed change with atempo."""
    if hz == AFINACAO_PADRAO:
        return None
    base = 48000
    taxa = round(base * hz / AFINACAO_PADRAO)
    return f"aresample={base},asetrate={taxa},aresample={base},atempo={base / taxa:.6f}"


def rotulo_formato(chave: str) -> str:
    return t("fmt.original") if chave == "original" else chave


def rotulo_qualidade(chave: str) -> str:
    return t(f"q.{chave}")

HOSTS_YOUTUBE = {
    "youtube.com", "www.youtube.com", "m.youtube.com",
    "music.youtube.com", "youtu.be", "www.youtu.be",
}

NOMES_RESERVADOS_WINDOWS = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

CARACTERES_PROIBIDOS = '<>:"/\\|?*'


MODO_PLAYLIST = "playlist"      # uma playlist  -> .zip
MODO_INDIVIDUAL = "individual"  # uma música    -> arquivo de áudio solto
MODO_LINKS = "links"            # vários links  -> .zip

_ID_VIDEO = re.compile(r"^[A-Za-z0-9_-]{11}$")


class ErroValidacao(Exception):
    """Erro de entrada do usuário, com mensagem pronta para exibição."""


# --------------------------------------------------------------------------
# Validações
# --------------------------------------------------------------------------

def validar_url(url: str) -> str:
    """Confere se a URL é de uma playlist do YouTube e devolve a URL
    normalizada (https://www.youtube.com/playlist?list=ID)."""
    url = (url or "").strip()
    if not url:
        raise ErroValidacao(t("val.playlist_empty"))

    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url

    try:
        partes = urlparse(url)
    except ValueError:
        raise ErroValidacao(t("val.url_invalid"))

    host = (partes.hostname or "").lower()
    if host not in HOSTS_YOUTUBE:
        raise ErroValidacao(t("val.not_youtube_playlist", host=host or url))

    lista = parse_qs(partes.query).get("list", [""])[0].strip()
    if not lista:
        raise ErroValidacao(t("val.no_list"))

    if lista in ("WL", "LL", "LM"):
        raise ErroValidacao(t("val.personal_list"))

    if not re.fullmatch(r"[A-Za-z0-9_-]{10,64}", lista):
        raise ErroValidacao(t("val.list_id_bad", id=lista))

    if lista.startswith(("RD", "UL")):
        raise ErroValidacao(t("val.mix"))

    return f"https://www.youtube.com/playlist?list={lista}"


def _partes_url(url: str):
    url = (url or "").strip()
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    try:
        partes = urlparse(url)
    except ValueError:
        raise ErroValidacao(t("val.url_invalid"))
    return url, partes, (partes.hostname or "").lower()


def id_do_video(url: str) -> str | None:
    """Extrai o ID de 11 caracteres de qualquer formato de link de vídeo do
    YouTube (watch?v=, youtu.be/, shorts/, embed/, live/), ou None."""
    try:
        _, partes, host = _partes_url(url)
    except ErroValidacao:
        return None
    if host not in HOSTS_YOUTUBE:
        return None
    if host.endswith("youtu.be"):
        candidato = partes.path.strip("/").split("/")[0]
    else:
        candidato = parse_qs(partes.query).get("v", [""])[0]
        if not candidato:
            m = re.match(r"^/(shorts|embed|live|v)/([^/?#]+)", partes.path)
            candidato = m.group(2) if m else ""
    candidato = candidato.strip()
    return candidato if _ID_VIDEO.match(candidato) else None


def validar_url_video(url: str) -> str:
    """Confere se a URL é de um vídeo/música do YouTube e devolve
    https://www.youtube.com/watch?v=ID (sem a playlist, se houver)."""
    if not (url or "").strip():
        raise ErroValidacao(t("val.song_empty"))
    _, partes, host = _partes_url(url)
    if host not in HOSTS_YOUTUBE:
        raise ErroValidacao(t("val.not_youtube_video", host=host or url))
    vid = id_do_video(url)
    if not vid:
        if parse_qs(partes.query).get("list"):
            raise ErroValidacao(t("val.is_playlist"))
        raise ErroValidacao(t("val.no_video_id"))
    return f"https://www.youtube.com/watch?v={vid}"


def validar_links(texto: str) -> list[tuple[str, str]]:
    """Valida vários links (um por linha, ou separados por espaço/vírgula).
    Cada link pode ser de uma música ou de uma playlist.
    Devolve [(tipo, url_normalizada)] sem repetições, na ordem colada."""
    pedacos = [p for p in re.split(r"[\s,;]+", texto or "") if p]
    if not pedacos:
        raise ErroValidacao(t("val.links_empty"))

    links: list[tuple[str, str]] = []
    vistos: set[str] = set()
    erros: list[str] = []
    for i, bruto in enumerate(pedacos, 1):
        try:
            # Link de música (mesmo que venha com &list=) tem prioridade:
            # quem cola vários links normalmente quer aquela faixa específica.
            if id_do_video(bruto):
                item = ("video", validar_url_video(bruto))
            else:
                item = ("playlist", validar_url(bruto))
        except ErroValidacao as e:
            curto = bruto if len(bruto) <= 50 else bruto[:47] + "..."
            erros.append(t("val.links_item", i=i, link=curto, msg=str(e).splitlines()[0]))
            continue
        if item[1] not in vistos:
            vistos.add(item[1])
            links.append(item)

    if erros:
        extra = t("val.links_more", n=len(erros) - 6) if len(erros) > 6 else ""
        raise ErroValidacao(t("val.links_bad", bad=len(erros), total=len(pedacos),
                              list="\n".join(erros[:6]), more=extra))
    return links


def contar_links(texto: str) -> tuple[int, int]:
    """Contagem rápida para a interface: (válidos, inválidos), sem repetidos."""
    validos, invalidos, vistos = 0, 0, set()
    for bruto in (p for p in re.split(r"[\s,;]+", texto or "") if p):
        try:
            url = validar_url_video(bruto) if id_do_video(bruto) else validar_url(bruto)
        except ErroValidacao:
            invalidos += 1
            continue
        if url not in vistos:
            vistos.add(url)
            validos += 1
    return validos, invalidos


def validar_nome_zip(nome: str) -> str:
    """Valida o nome escolhido para o .zip e devolve-o já com a extensão."""
    nome = (nome or "").strip()
    if nome.lower().endswith(".zip"):
        nome = nome[:-4].rstrip()
    if not nome:
        raise ErroValidacao(t("val.name_empty"))

    ruins = sorted({c for c in nome if c in CARACTERES_PROIBIDOS or ord(c) < 32})
    if ruins:
        mostrar = " ".join(repr(c)[1:-1] if ord(c) >= 32 else t("val.invisible") for c in ruins)
        raise ErroValidacao(t("val.name_chars", chars=mostrar, forbidden=" ".join(CARACTERES_PROIBIDOS)))
    if nome.endswith("."):
        raise ErroValidacao(t("val.name_dot"))
    if nome.split(".")[0].upper() in NOMES_RESERVADOS_WINDOWS:
        raise ErroValidacao(t("val.name_reserved", name=nome))
    if len(nome) > 150:
        raise ErroValidacao(t("val.name_long"))

    return nome + ".zip"


def validar_diretorio(caminho: str) -> str:
    """Confere se a pasta existe (ou pode ser criada) e se é gravável."""
    caminho = (caminho or "").strip()
    if not caminho:
        raise ErroValidacao(t("val.folder_empty"))
    caminho = os.path.abspath(os.path.expanduser(caminho))

    if os.path.exists(caminho) and not os.path.isdir(caminho):
        raise ErroValidacao(t("val.folder_is_file", path=caminho))

    if not os.path.exists(caminho):
        try:
            os.makedirs(caminho, exist_ok=True)
        except OSError as e:
            raise ErroValidacao(t("val.folder_create", path=caminho, error=e.strerror or e))

    # Testa a escrita de fato (os.access engana em alguns sistemas).
    try:
        fd, teste = tempfile.mkstemp(prefix=".teste_escrita_", dir=caminho)
        os.close(fd)
        os.remove(teste)
    except OSError:
        raise ErroValidacao(t("val.folder_write", path=caminho))
    return caminho


def nome_zip_da_playlist(titulo: str) -> str:
    """Transforma o título da playlist num nome de .zip válido em qualquer sistema."""
    nome = nome_seguro(titulo, limite=120) if titulo else ""
    if not nome or nome == "sem_titulo":
        nome = "playlist"
    if nome.split(".")[0].upper() in NOMES_RESERVADOS_WINDOWS:
        nome = "_" + nome
    return nome + ".zip"


def nome_disponivel(pasta: str, nome_zip: str, precisa_pasta: bool = False) -> str:
    """Se já existir um .zip (ou pasta) com esse nome, acrescenta (2), (3)...
    para nunca sobrescrever algo sem o usuário ter pedido."""
    base = nome_zip[:-4]
    candidato, i = nome_zip, 2
    while (os.path.exists(os.path.join(pasta, candidato))
           or (precisa_pasta and os.path.exists(os.path.join(pasta, candidato[:-4])))):
        candidato = f"{base} ({i}).zip"
        i += 1
    return candidato


def arquivo_disponivel(pasta: str, nome: str) -> str:
    """Como nome_disponivel, mas para qualquer extensão: musica.mp3 -> musica (2).mp3."""
    base, ext = os.path.splitext(nome)
    candidato, i = nome, 2
    while os.path.exists(os.path.join(pasta, candidato)):
        candidato = f"{base} ({i}){ext}"
        i += 1
    return candidato


def espaco_livre_mb(caminho: str) -> float:
    try:
        return shutil.disk_usage(caminho).free / (1024 * 1024)
    except OSError:
        return float("inf")


# --------------------------------------------------------------------------
# Modo portátil: tudo (ferramentas, atualizações, configurações) fica na
# pasta do programa. Estrutura da pasta portátil:
#
#   TocaZip/
#     TocaZip.exe
#     _internal/            (Python, Tkinter, yt-dlp embutidos)
#     ffmpeg/bin/           ffmpeg.exe, ffprobe.exe (+ DLLs)
#     deno/deno.exe         interpretador JavaScript usado pelo yt-dlp
#     atualizacoes/         yt-dlp baixado pelo botão "Atualizar yt-dlp"
#     tocazip_config.json   últimas escolhas do usuário
# --------------------------------------------------------------------------

def pasta_do_programa() -> str:
    """Pasta do .exe (quando empacotado) ou do script .py."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def pasta_recursos() -> str:
    """Pasta dos arquivos embutidos (ícone). Empacotado pelo PyInstaller,
    é a pasta _internal (sys._MEIPASS)."""
    return getattr(sys, "_MEIPASS", pasta_do_programa())


def _pastas_ferramentas() -> list[str]:
    base = pasta_do_programa()
    return [os.path.join(base, "ffmpeg", "bin"), os.path.join(base, "ffmpeg"),
            os.path.join(base, "deno"), base]


ARQUIVO_ATUALIZACAO = os.path.join(pasta_do_programa(), "atualizacoes", "yt_dlp.whl")
ARQUIVO_CONFIG = os.path.join(pasta_do_programa(), "tocazip_config.json")


def _zip_tem_ytdlp(caminho: str) -> str | None:
    """Se o arquivo for um pacote válido do yt-dlp, devolve a versão dele."""
    try:
        with zipfile.ZipFile(caminho) as zf:
            texto = zf.read("yt_dlp/version.py").decode("utf-8", "replace")
            zf.getinfo("yt_dlp/__init__.py")
    except (OSError, KeyError, zipfile.BadZipFile):
        return None
    m = re.search(r"__version__\s*=\s*['\"]([^'\"]+)", texto)
    return m.group(1) if m else None


def _tupla_versao(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v or "0"))


def preparar_ambiente() -> None:
    """Deve rodar antes de qualquer 'import yt_dlp'.
    1) Coloca ffmpeg e deno da pasta do programa no início do PATH, para o
       yt-dlp encontrá-los sem nada instalado no computador.
    2) Se houver um yt-dlp mais novo em atualizacoes/, usa ele no lugar do
       embutido (pacotes .whl do yt-dlp podem ser importados direto do zip)."""
    extras = [p for p in _pastas_ferramentas() if os.path.isdir(p)]
    if extras:
        os.environ["PATH"] = os.pathsep.join(extras + [os.environ.get("PATH", "")])

    if os.path.isfile(ARQUIVO_ATUALIZACAO) and ARQUIVO_ATUALIZACAO not in sys.path:
        versao_nova = _zip_tem_ytdlp(ARQUIVO_ATUALIZACAO)
        versao_embutida = _versao_embutida()
        if versao_nova and _tupla_versao(versao_nova) > _tupla_versao(versao_embutida):
            sys.path.insert(0, ARQUIVO_ATUALIZACAO)


def _versao_embutida() -> str:
    """Versão do yt-dlp que veio com o programa, SEM importá-lo (importar
    agora impediria trocar pela versão atualizada depois)."""
    # No executável, o gerador grava a versão em _internal/versao_ytdlp.txt
    arq = os.path.join(pasta_recursos(), "versao_ytdlp.txt")
    try:
        if os.path.isfile(arq):
            return open(arq, encoding="utf-8").read().strip() or "0"
        import importlib.util
        spec = importlib.util.find_spec("yt_dlp")  # nível superior: não importa
        for local in (spec.submodule_search_locations or []) if spec else []:
            caminho = os.path.join(local, "version.py")
            if os.path.isfile(caminho):
                m = re.search(r"__version__\s*=\s*['\"]([^'\"]+)",
                              open(caminho, encoding="utf-8").read())
                if m:
                    return m.group(1)
    except (ImportError, ValueError, OSError):
        pass
    return "0"


def localizar_ffmpeg() -> str | None:
    """Procura o ffmpeg primeiro ao lado do programa e depois no PATH do
    sistema. Devolve a pasta onde ele está."""
    exe = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    probe = "ffprobe.exe" if os.name == "nt" else "ffprobe"
    for pasta in _pastas_ferramentas() + [pasta_recursos()]:
        if os.path.isfile(os.path.join(pasta, exe)) and os.path.isfile(os.path.join(pasta, probe)):
            return pasta
    achado = shutil.which("ffmpeg")
    if achado and shutil.which("ffprobe"):
        return os.path.dirname(achado)
    return None


def ffmpeg_disponivel() -> bool:
    return localizar_ffmpeg() is not None


def localizar_deno() -> str | None:
    return shutil.which("deno")


def ytdlp_disponivel() -> tuple[bool, str]:
    try:
        import yt_dlp  # noqa: F401
        from yt_dlp.version import __version__
        return True, __version__
    except ImportError:
        return False, ""


def ytdlp_vem_da_atualizacao() -> bool:
    try:
        import yt_dlp
        return os.path.normcase(ARQUIVO_ATUALIZACAO) in os.path.normcase(yt_dlp.__file__ or "")
    except ImportError:
        return False


def atualizar_ytdlp(eventos: "Eventos | None" = None) -> tuple[str, bool]:
    """Baixa a versão mais recente do yt-dlp (do PyPI) para a pasta
    atualizacoes/. Devolve (versão, houve_mudança). Vale após reiniciar."""
    import json
    import urllib.request

    def log(m):
        if eventos:
            eventos.log(m, "info")


    pasta = os.path.dirname(ARQUIVO_ATUALIZACAO)
    try:
        os.makedirs(pasta, exist_ok=True)
        teste = os.path.join(pasta, ".teste")
        open(teste, "w").close()
        os.remove(teste)
    except OSError:
        raise ErroValidacao(t("upd.no_write", path=pasta))

    cabecalho = {"User-Agent": "TocaZip"}
    log(t("upd.checking"))
    try:
        req = urllib.request.Request("https://pypi.org/pypi/yt-dlp/json", headers=cabecalho)
        with urllib.request.urlopen(req, timeout=20) as r:
            dados = json.load(r)
    except Exception as e:  # noqa: BLE001
        raise ErroValidacao(traduzir_erro(str(e)))

    ultima = dados["info"]["version"]
    _, atual = ytdlp_disponivel()
    if _tupla_versao(ultima) <= _tupla_versao(atual):
        return ultima, False

    roda = next((u for u in dados.get("urls", [])
                 if u.get("packagetype") == "bdist_wheel" and u["filename"].endswith("none-any.whl")),
                None)
    if not roda:
        raise ErroValidacao(t("upd.no_package"))

    log(t("upd.downloading", v=ultima))
    parcial = ARQUIVO_ATUALIZACAO + ".parcial"
    try:
        req = urllib.request.Request(roda["url"], headers=cabecalho)
        with urllib.request.urlopen(req, timeout=60) as r, open(parcial, "wb") as f:
            shutil.copyfileobj(r, f)
        if _zip_tem_ytdlp(parcial) != ultima:
            raise ErroValidacao(t("upd.corrupted"))
        os.replace(parcial, ARQUIVO_ATUALIZACAO)
    except ErroValidacao:
        raise
    except Exception as e:  # noqa: BLE001
        raise ErroValidacao(traduzir_erro(str(e)))
    finally:
        if os.path.exists(parcial):
            try:
                os.remove(parcial)
            except OSError:
                pass
    return ultima, True


# --------------------------------------------------------------------------
# New TocaZip versions (GitHub releases)
# --------------------------------------------------------------------------

API_ULTIMA_RELEASE = "https://api.github.com/repos/Demonity11/TocaZip/releases/latest"


def versao_mais_nova(candidata: str, atual: str) -> bool:
    """True if `candidata` (e.g. "v1.2.0") is newer than `atual` (e.g. "1.1.0")."""
    a, b = _tupla_versao(candidata), _tupla_versao(atual)
    return bool(a) and bool(b) and a > b


def verificar_nova_versao(versao_atual: str, timeout: float = 10) -> dict | None:
    """Asks GitHub for the latest release. Returns {"versao", "url", "notas"} when it
    is newer than the running version, otherwise None. Network errors return None
    (never bother the user because the check failed)."""
    import json
    import urllib.request

    if not versao_atual or versao_atual == "dev":
        return None
    try:
        req = urllib.request.Request(API_ULTIMA_RELEASE, headers={
            "User-Agent": "TocaZip", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            dados = json.load(r)
    except Exception:  # noqa: BLE001
        return None
    tag = str(dados.get("tag_name") or "")
    if dados.get("draft") or dados.get("prerelease") or not versao_mais_nova(tag, versao_atual):
        return None
    return {
        "versao": tag.lstrip("v"),
        "url": dados.get("html_url") or "https://github.com/Demonity11/TocaZip/releases/latest",
        "notas": str(dados.get("body") or "")[:1500],
    }


def carregar_config() -> dict:
    import json
    try:
        with open(ARQUIVO_CONFIG, encoding="utf-8") as f:
            dados = json.load(f)
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def salvar_config(dados: dict) -> None:
    import json
    try:
        with open(ARQUIVO_CONFIG, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
    except OSError:
        pass  # pasta somente leitura (ex.: CD): apenas não guarda as escolhas


# --------------------------------------------------------------------------
# Tradução de erros do yt-dlp para mensagens compreensíveis
# --------------------------------------------------------------------------

_TRADUCOES = [
    (r"private video|vídeo privado", "err.private"),
    (r"video unavailable|this video is not available|has been removed|"
     r"account associated with this video has been terminated", "err.unavailable"),
    (r"sign in to confirm your age|age[- ]restricted|inappropriate for some users", "err.age"),
    (r"sign in to confirm you.?re not a bot", "err.bot"),
    (r"not available in your country|blocked it in your country|geo.?restrict", "err.geo"),
    (r"members[- ]only|join this channel", "err.members"),
    (r"premieres? in|live event will begin|this live event", "err.premiere"),
    (r"copyright", "err.copyright"),
    (r"the playlist does not exist|playlist.*(does not exist|unavailable)|"
     r"unable to recognize playlist|404", "err.playlist_missing"),
    (r"http error 403|forbidden", "err.403"),
    (r"http error 429|too many requests", "err.429"),
    (r"getaddrinfo|name or service not known|nodename nor servname|"
     r"temporary failure in name resolution|no address associated", "err.dns"),
    (r"timed out|timeout", "err.timeout"),
    (r"connection (reset|refused|aborted)|remote end closed|network is unreachable", "err.connection"),
    (r"certificate verify failed|ssl", "err.ssl"),
    (r"ffmpeg|ffprobe", "err.ffmpeg"),
    (r"no space left|errno 28|disk full", "err.disk"),
    (r"permission denied|errno 13", "err.permission"),
    (r"javascript runtime|js-runtimes|n challenge|signature (extraction|solving)", "err.js"),
    (r"requested format is not available", "err.format"),
]

_PREFIXO_TECNICO = re.compile(r"^\s*(ERROR:\s*)?(\[[^\]]+\]\s*)?([\w-]{11}:\s*)?")


def traduzir_erro(msg: str) -> str:
    """Turns a technical yt-dlp message into a clear one in the current language.
    Looks at ERROR lines first, so warnings mixed in do not mislead."""
    texto = str(msg or "")
    linhas = [l.strip() for l in texto.splitlines() if l.strip()]
    erros = [l for l in linhas if l.startswith("ERROR")]
    foco = "\n".join(erros or [l for l in linhas if not l.startswith("WARNING")] or linhas)
    baixo = foco.lower()
    for padrao, chave in _TRADUCOES:
        if re.search(padrao, baixo):
            return t(chave)
    ultima = (foco.splitlines() or [""])[-1]
    limpo = _PREFIXO_TECNICO.sub("", ultima).strip()
    return t("err.unexpected", msg=limpo[:300] or t("err.no_details"))


# --------------------------------------------------------------------------
# Processo de download
# --------------------------------------------------------------------------

def nome_seguro(texto: str, limite: int = 120) -> str:
    texto = (texto or "").replace(":", " -").replace('"', "'")
    texto = re.sub(r"[/\\|]", "-", texto)
    texto = re.sub(r"[<>?*\x00-\x1f]", "", texto).strip(" .")
    texto = re.sub(r"\s+", " ", texto)
    return (texto[:limite].rstrip(" .")) or "sem_titulo"


class Cancelado(Exception):
    pass


@dataclass
class Configuracao:
    url: str               # playlist ou música (modos playlist/individual)
    nome_zip: str | None   # já validado, com .zip; None = usar o título da playlist
    pasta_destino: str     # já validada
    formato: str           # chave de FORMATOS
    qualidade: str = "192"  # usada em mp3/m4a/opus
    numerar: bool = True
    manter_arquivos: bool = False  # manter a pasta com as músicas além do .zip
    modo: str = MODO_PLAYLIST
    links: list[tuple[str, str]] = field(default_factory=list)  # modo "vários links"
    afinacao: int = AFINACAO_PADRAO  # A4 in Hz; needs conversion (ignored for "original")


@dataclass
class Resultado:
    caminho_zip: str = ""
    arquivos: list[str] = field(default_factory=list)  # modo individual: arquivo(s) final(is)
    total: int = 0
    baixadas: list[str] = field(default_factory=list)
    falhas: list[tuple[str, str]] = field(default_factory=list)  # (título, motivo)
    cancelado: bool = False


class Eventos:
    """Callbacks chamados a partir da thread de download.
    A interface deve repassá-los para a thread principal."""

    def __init__(self,
                 log: Callable[[str, str], None] = lambda m, n="info": None,
                 progresso_geral: Callable[[int, int], None] = lambda a, t: None,
                 progresso_item: Callable[[float, str], None] = lambda p, t: None,
                 status: Callable[[str], None] = lambda s: None):
        self.log = log
        self.progresso_geral = progresso_geral
        self.progresso_item = progresso_item
        self.status = status


# Avisos técnicos do yt-dlp que não exigem nenhuma ação do usuário enquanto
# o download funciona. Se algum deles virar um problema de verdade, o vídeo
# falha e o erro é traduzido por traduzir_erro().
_AVISOS_IGNORADOS = (
    "javascript runtime", "js-runtimes", "js runtime", "jsc ",
    "falling back", "nsig", "n challenge", "unable to extract", "sabr",
    "po token", "gvs po", "missing formats", "some formats may be missing",
    "web client", "android client", "ios client", "tv client",
    "deprecated", "unavailable videos are hidden",
)


class _LoggerSilencioso:
    """Recebe as mensagens internas do yt-dlp e só repassa avisos relevantes,
    cada um no máximo uma vez por download de playlist."""

    def __init__(self, eventos: Eventos, ja_vistos: set | None = None):
        self.eventos = eventos
        self.ja_vistos = ja_vistos if ja_vistos is not None else set()

    def debug(self, msg):  # noqa: D401
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        m = str(msg)
        baixo = m.lower()
        if any(x in baixo for x in _AVISOS_IGNORADOS):
            return
        # Remove o prefixo "[youtube] abc123xyz00:" para que o mesmo aviso em
        # vídeos diferentes seja reconhecido como repetido.
        chave = re.sub(r"^\s*(\[[^\]]+\]\s*)?([\w-]{11}:\s*)?", "", m)[:120]
        if chave in self.ja_vistos:
            return
        self.ja_vistos.add(chave)
        self.eventos.log(t("log.warning", msg=m[:200]), "aviso")

    def error(self, msg):
        pass  # tratado pela exceção


class Baixador:
    def __init__(self, cfg: Configuracao, eventos: Eventos):
        self.cfg = cfg
        self.ev = eventos
        self._cancelar = threading.Event()
        self._avisos_vistos: set[str] = set()

    def cancelar(self):
        self._cancelar.set()

    @property
    def cancelado(self) -> bool:
        return self._cancelar.is_set()

    # ---------------- etapas ----------------

    def _listar_playlist(self, yt_dlp, url: str | None = None):
        url = url or self.cfg.url
        self.ev.status(t("dl.reading_playlist"))
        self.ev.log(t("dl.querying_playlist"))
        opcoes = {
            "extract_flat": "in_playlist",
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "logger": _LoggerSilencioso(self.ev, self._avisos_vistos),
            "socket_timeout": 20,
        }
        with yt_dlp.YoutubeDL(opcoes) as ydl:
            info = ydl.extract_info(url, download=False)

        if not info:
            raise RuntimeError("playlist does not exist")
        entradas = [e for e in (info.get("entries") or []) if e]
        titulo = info.get("title") or "Playlist"
        if not entradas:
            raise ErroValidacao(t("dl.playlist_empty"))
        return titulo, entradas

    def _opcoes_download(self, pasta_tmp: str, prefixo: str):
        codec, _ext, _ = FORMATOS[self.cfg.formato]

        def gancho(d):
            if self._cancelar.is_set():
                raise Cancelado()
            if d.get("status") == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                feito = d.get("downloaded_bytes") or 0
                pct = (feito / total * 100) if total else 0.0
                vel = d.get("speed")
                vel_txt = f"{vel / 1024 / 1024:.2f} MB/s" if vel else ""
                self.ev.progresso_item(pct, t("dl.downloading_pct", pct=f"{pct:.0f}", speed=vel_txt))
            elif d.get("status") == "finished":
                self.ev.progresso_item(100.0, t("dl.converting") if codec else t("dl.finishing"))

        opcoes = {
            "outtmpl": os.path.join(pasta_tmp, prefixo + "%(title)s.%(ext)s"),
            "restrictfilenames": False,
            "windowsfilenames": True,
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "logger": _LoggerSilencioso(self.ev, self._avisos_vistos),
            "progress_hooks": [gancho],
            "socket_timeout": 30,
            "retries": 5,
            "fragment_retries": 5,
            "overwrites": True,
            "postprocessors": [],
        }
        local = localizar_ffmpeg()
        if local:
            opcoes["ffmpeg_location"] = local

        filtro = filtro_afinacao(self.cfg.afinacao) if codec else None
        if codec is None:
            # Sem conversão: pega o melhor áudio disponível, preferindo m4a
            opcoes["format"] = "bestaudio[ext=m4a]/bestaudio/best"
        else:
            if filtro and codec == "m4a":
                # A filter needs re-encoding: start from a source that is NOT already
                # AAC, otherwise yt-dlp just copies the audio and the filter fails.
                opcoes["format"] = "bestaudio[acodec^=opus]/bestaudio[ext=webm]/bestaudio/best"
            elif filtro and codec == "opus":
                opcoes["format"] = "bestaudio[ext=m4a]/bestaudio[acodec^=mp4a]/bestaudio/best"
            elif codec == "m4a":
                opcoes["format"] = "bestaudio[ext=m4a]/bestaudio/best"
            elif codec == "opus":
                opcoes["format"] = "bestaudio[acodec=opus]/bestaudio/best"
            else:
                opcoes["format"] = "bestaudio/best"
            if filtro:
                opcoes["postprocessor_args"] = {"extractaudio": ["-af", filtro]}
            pp = {"key": "FFmpegExtractAudio", "preferredcodec": codec}
            if codec in ("mp3", "m4a", "opus"):
                pp["preferredquality"] = self.cfg.qualidade
            opcoes["postprocessors"].append(pp)
            # Metadados (título/artista) e capa embutida quando o formato aceita
            opcoes["postprocessors"].append({"key": "FFmpegMetadata", "add_metadata": True})
            if codec in ("mp3", "m4a", "flac", "opus"):
                opcoes["writethumbnail"] = True
                opcoes["postprocessors"].append(
                    {"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"})
                opcoes["postprocessors"].append({"key": "EmbedThumbnail"})
        return opcoes

    def _compactar(self, pasta_tmp: str, arquivos: list[str]) -> str:
        destino = os.path.join(self.cfg.pasta_destino, self.cfg.nome_zip)
        parcial = destino + ".parcial"
        self.ev.status(t("dl.creating_zip"))
        self.ev.log(t("dl.compressing", n=len(arquivos)))
        try:
            # Áudio já é comprimido: ZIP_STORED é muito mais rápido e o tamanho
            # final é praticamente o mesmo.
            with zipfile.ZipFile(parcial, "w", zipfile.ZIP_STORED, allowZip64=True) as zf:
                for i, nome in enumerate(arquivos, 1):
                    if self._cancelar.is_set():
                        raise Cancelado()
                    zf.write(os.path.join(pasta_tmp, nome), arcname=nome)
                    self.ev.progresso_item(i / len(arquivos) * 100, t("dl.compressing_n", i=i, n=len(arquivos)))
            os.replace(parcial, destino)
        except BaseException:
            if os.path.exists(parcial):
                try:
                    os.remove(parcial)
                except OSError:
                    pass
            raise
        return destino

    # ---------------- execução principal ----------------

    def executar(self) -> Resultado:
        import yt_dlp  # import tardio: a interface checa a instalação antes

        if self.cfg.modo == MODO_INDIVIDUAL:
            return self._executar_individual(yt_dlp)

        res = Resultado()
        if self.cfg.modo == MODO_LINKS:
            entradas = self._montar_lista_links(yt_dlp, res)
            if not self.cfg.nome_zip:
                self.cfg.nome_zip = nome_disponivel(self.cfg.pasta_destino, "tocazip.zip")
        else:
            titulo, entradas = self._listar_playlist(yt_dlp)
            self.ev.log(t("dl.playlist_found", title=titulo, n=len(entradas)), "ok")
            if not self.cfg.nome_zip:
                original = nome_zip_da_playlist(titulo)
                self.cfg.nome_zip = nome_disponivel(
                    self.cfg.pasta_destino, original, precisa_pasta=self.cfg.manter_arquivos)
                if self.cfg.nome_zip != original:
                    self.ev.log(t("dl.zip_renamed", old=original, new=self.cfg.nome_zip), "aviso")
                else:
                    self.ev.log(t("dl.zip_name", name=self.cfg.nome_zip))

        res.total = len(entradas) + len(res.falhas)  # falhas de playlists inteiras contam
        return self._baixar_para_zip(yt_dlp, entradas, res)

    def _montar_lista_links(self, yt_dlp, res: Resultado) -> list[dict]:
        """Transforma os links colados numa lista única de vídeos, expandindo
        playlists e ignorando músicas repetidas."""
        entradas: list[dict] = []
        ids: set[str] = set()
        n_video = sum(1 for t, _ in self.cfg.links if t == "video")
        n_pl = len(self.cfg.links) - n_video
        self.ev.log(t("dl.links_received", n=len(self.cfg.links), songs=n_video, playlists=n_pl))

        def adicionar(ent: dict):
            vid = ent.get("id") or id_do_video(ent.get("url") or "") or ent.get("url")
            if vid in ids:
                self.ev.log(t("dl.duplicate", title=ent.get("title") or ent.get("url")), "aviso")
                return
            ids.add(vid)
            entradas.append(ent)

        for tipo, url in self.cfg.links:
            if self._cancelar.is_set():
                raise Cancelado()
            if tipo == "video":
                adicionar({"id": id_do_video(url), "url": url, "title": None})
                continue
            try:
                titulo, itens = self._listar_playlist(yt_dlp, url)
            except Cancelado:
                raise
            except Exception as e:  # noqa: BLE001
                motivo = str(e) if isinstance(e, ErroValidacao) else traduzir_erro(str(e))
                res.falhas.append((t("dl.playlist_label", url=url), motivo))
                self.ev.log(t("dl.playlist_failed", url=url, msg=motivo), "erro")
                continue
            self.ev.log(t("dl.playlist_added", title=titulo, n=len(itens)), "ok")
            for ent in itens:
                adicionar(ent)

        if not entradas:
            raise ErroValidacao(t("dl.links_nothing"))
        return entradas

    @staticmethod
    def _url_da_entrada(ent: dict) -> str:
        vid = ent.get("id") or ""
        url = ent.get("url") or ent.get("webpage_url") or ""
        return url if url.startswith("http") else f"https://www.youtube.com/watch?v={vid}"

    def _baixar_uma(self, yt_dlp, url: str, pasta_tmp: str, prefixo: str):
        """Baixa um vídeo para pasta_tmp. Devolve (título, [arquivos novos]).
        Lança Cancelado, ou Exception com a mensagem original do yt-dlp."""
        antes = set(os.listdir(pasta_tmp))
        try:
            with yt_dlp.YoutubeDL(self._opcoes_download(pasta_tmp, prefixo)) as ydl:
                info = ydl.extract_info(url, download=True) or {}
        except Cancelado:
            raise
        except Exception as e:  # noqa: BLE001
            if self._cancelar.is_set() or "Cancelado" in repr(e):
                raise Cancelado()
            raise
        novos = sorted(
            f for f in set(os.listdir(pasta_tmp)) - antes
            if not f.endswith((".part", ".ytdl", ".jpg", ".webp", ".png", ".temp"))
        )
        return info.get("title"), novos

    def _baixar_para_zip(self, yt_dlp, entradas: list[dict], res: Resultado) -> Resultado:
        _, ext_final, _ = FORMATOS[self.cfg.formato]
        livre = espaco_livre_mb(self.cfg.pasta_destino)
        estimativa = len(entradas) * (35 if ext_final in ("flac", "wav") else 8) * 2  # temp + zip
        if livre < estimativa:
            self.ev.log(t("dl.low_space", free=f"{livre:.0f}", need=f"{estimativa:.0f}"), "aviso")

        pasta_tmp = tempfile.mkdtemp(prefix=".baixando_", dir=self.cfg.pasta_destino)
        total = len(entradas)
        digitos = max(2, len(str(total)))
        arquivos_ok: list[str] = []

        try:
            for i, ent in enumerate(entradas, 1):
                if self._cancelar.is_set():
                    raise Cancelado()

                url_v = self._url_da_entrada(ent)
                titulo_v = ent.get("title") or url_v

                self.ev.progresso_geral(i - 1, total)
                self.ev.status(f"[{i}/{total}] {ent.get('title') or t('dl.getting_title')}")
                self.ev.progresso_item(0, t("dl.preparing"))

                if titulo_v in ("[Private video]", "[Deleted video]"):
                    motivo = t("dl.private") if "Private" in titulo_v else t("dl.deleted")
                    res.falhas.append((titulo_v, motivo))
                    self.ev.log(f"✗ {i:>{digitos}}. {titulo_v} — {motivo}", "erro")
                    continue

                prefixo = f"{i:0{digitos}d} - " if self.cfg.numerar else ""
                try:
                    titulo_real, novos = self._baixar_uma(yt_dlp, url_v, pasta_tmp, prefixo)
                except Cancelado:
                    raise
                except Exception as e:  # noqa: BLE001
                    motivo = traduzir_erro(str(e))
                    res.falhas.append((titulo_v, motivo))
                    self.ev.log(f"✗ {i:>{digitos}}. {titulo_v} — {motivo}", "erro")
                    continue

                titulo_v = titulo_real or titulo_v
                if not novos:
                    res.falhas.append((titulo_v, t("dl.no_file")))
                    self.ev.log(f"✗ {i:>{digitos}}. {titulo_v} — {t('dl.no_file_short')}", "erro")
                    continue

                arquivos_ok.extend(novos)
                res.baixadas.append(titulo_v)
                self.ev.log(f"✓ {i:>{digitos}}. {titulo_v}", "ok")

            self.ev.progresso_geral(total, total)

            if not arquivos_ok:
                raise ErroValidacao(t("dl.none_downloaded"))

            res.caminho_zip = self._compactar(pasta_tmp, sorted(arquivos_ok))

            if self.cfg.manter_arquivos:
                pasta_final = os.path.join(self.cfg.pasta_destino, self.cfg.nome_zip[:-4])
                os.makedirs(pasta_final, exist_ok=True)
                for nome in arquivos_ok:
                    shutil.move(os.path.join(pasta_tmp, nome), os.path.join(pasta_final, nome))
                self.ev.log(t("dl.loose_kept", path=pasta_final))
            return res

        except Cancelado:
            res.cancelado = True
            return res
        finally:
            shutil.rmtree(pasta_tmp, ignore_errors=True)

    def _executar_individual(self, yt_dlp) -> Resultado:
        """Baixa uma única música direto na pasta escolhida, sem .zip."""
        res = Resultado(total=1)
        pasta_tmp = tempfile.mkdtemp(prefix=".baixando_", dir=self.cfg.pasta_destino)
        try:
            self.ev.progresso_geral(0, 1)
            self.ev.status(t("dl.downloading_song"))
            self.ev.progresso_item(0, t("dl.preparing"))
            self.ev.log(t("dl.querying_song"))
            try:
                titulo, novos = self._baixar_uma(yt_dlp, self.cfg.url, pasta_tmp, "")
            except Cancelado:
                raise
            except Exception as e:  # noqa: BLE001
                raise ErroValidacao(traduzir_erro(str(e)))
            if not novos:
                raise ErroValidacao(t("dl.no_file"))

            for nome in novos:
                final = arquivo_disponivel(self.cfg.pasta_destino, nome)
                if final != nome:
                    self.ev.log(t("dl.file_renamed", old=nome, new=final), "aviso")
                caminho = os.path.join(self.cfg.pasta_destino, final)
                shutil.move(os.path.join(pasta_tmp, nome), caminho)
                res.arquivos.append(caminho)

            res.baixadas.append(titulo or os.path.splitext(novos[0])[0])
            self.ev.progresso_geral(1, 1)
            self.ev.log(f"✓ {res.baixadas[0]}", "ok")
            return res
        except Cancelado:
            res.cancelado = True
            return res
        finally:
            shutil.rmtree(pasta_tmp, ignore_errors=True)


preparar_ambiente()
