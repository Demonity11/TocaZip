"""
Translations for TocaZip (desktop). Each key maps to a text per language.

Usage:  t("key", name=value)   ->  text in the current language, formatted.
Adding a language: add a new dict to TEXTS with the same keys (the test
suite checks that no key is missing).
"""

from __future__ import annotations

import locale
import os

LANGUAGES = {"en": "English", "pt": "Português"}
DEFAULT = "en"

_current = DEFAULT


def detect_language() -> str:
    """System language if supported, otherwise English."""
    candidates = [os.environ.get(v, "") for v in ("LC_ALL", "LC_MESSAGES", "LANG")]
    try:
        candidates.append(locale.getlocale()[0] or "")
    except (ValueError, TypeError):
        pass
    if os.name == "nt":
        try:
            import ctypes
            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            candidates.append(locale.windows_locale.get(lang_id, ""))
        except (AttributeError, OSError):
            pass
    for c in candidates:
        code = (c or "").lower()[:2]
        if code in LANGUAGES:
            return code
        if code and "portug" in (c or "").lower():
            return "pt"
    return DEFAULT


def set_language(code: str) -> None:
    global _current
    _current = code if code in LANGUAGES else DEFAULT


def get_language() -> str:
    return _current


def t(key: str, **kw) -> str:
    text = TEXTS.get(_current, {}).get(key) or TEXTS[DEFAULT].get(key) or key
    return text.format(**kw) if kw else text


TEXTS: dict[str, dict[str, str]] = {
    "en": {
        # ---------- app ----------
        "app.subtitle": "Songs and playlists from YouTube, one by one or all in a .zip",
        "app.language": "Language:",

        # ---------- modes ----------
        "mode.label": "Download:",
        "mode.playlist": "A playlist",
        "mode.single": "A single song",
        "mode.links": "Multiple links",
        "mode.playlist.url": "Playlist URL:",
        "mode.playlist.hint": "E.g. https://www.youtube.com/playlist?list=PL...  →  creates a .zip",
        "mode.playlist.button": "⬇  Download playlist",
        "mode.playlist.status": "Ready. Paste the URL of a public playlist.",
        "mode.single.url": "Song link:",
        "mode.single.hint": "E.g. https://www.youtube.com/watch?v=...  or  https://youtu.be/...  →  "
                            "saves the audio file straight to the folder",
        "mode.single.button": "⬇  Download song",
        "mode.single.status": "Ready. Paste the link of a song.",
        "mode.links.url": "Links:",
        "mode.links.hint": "One link per line: songs and/or playlists. Duplicates are skipped  →  creates a .zip",
        "mode.links.button": "⬇  Download all",
        "mode.links.status": "Ready. Paste the links, one per line.",

        # ---------- form ----------
        "form.paste": "Paste",
        "form.clear": "Clear",
        "form.zip_name": ".zip name:",
        "form.use_title": "Use the playlist name",
        "form.use_title_hint": "(the playlist title will be used)",
        "form.save_to": "Save to:",
        "form.browse": "Browse...",
        "form.where_to_save": "Where to save?",
        "form.options": "Options",
        "form.format": "Format:",
        "form.quality": "Quality:",
        "form.number": "Number the tracks in order (01 - , 02 - ...)",
        "form.keep": "Also keep a folder with the loose files",
        "form.cancel": "Cancel",
        "form.open_folder": "Open folder",
        "form.update": "Update yt-dlp",
        "form.total": "Total:",
        "form.current": "Current song:",
        "form.log": "Log",
        "form.tuning": "Tuning (A4):",
        "form.tuning_hint": "Changes the pitch without changing the speed. 440 Hz keeps the song as it is.",
        "form.check_updates": "Check for new TocaZip versions when opening",
        "tune.default": "440 Hz (standard)",
        "dlg.app_update.title": "New version of TocaZip",
        "dlg.app_update": "TocaZip {v} is available (you have {atual}).\n\nOpen the download page?\n\n{notes}",
        "log.app_update": "TocaZip {v} is available: {url}",
        "form.links_count": "{n} link(s)",
        "form.links_count_bad": "{ok} valid, {bad} invalid",

        "fmt.original": "original (no conversion)",
        "q.320": "320 kbps (best)",
        "q.256": "256 kbps",
        "q.192": "192 kbps (recommended)",
        "q.128": "128 kbps (smaller files)",

        # ---------- dialogs (GUI) ----------
        "dlg.clipboard_empty": "The clipboard is empty.",
        "dlg.folder_missing": "The selected folder does not exist yet.",
        "dlg.folder_open_error": "Could not open the folder:\n{error}",
        "dlg.ytdlp_missing.title": "yt-dlp not installed",
        "dlg.ytdlp_missing": "This program uses the yt-dlp library to access YouTube.\n\n"
                             "Install it with:\n    pip install -U yt-dlp\n\nThen open the program again.",
        "dlg.invalid_link": "Invalid link",
        "dlg.invalid_links": "Invalid links",
        "dlg.invalid_name": "Invalid file name",
        "dlg.invalid_name_tip": "Tip: tick \"Use the playlist name\" to have the name chosen automatically.",
        "dlg.invalid_folder": "Invalid folder",
        "dlg.no_ffmpeg.title": "ffmpeg not found",
        "dlg.no_ffmpeg": "Converting to {fmt} requires ffmpeg, which was not found on this computer.\n\n"
                         "Download in the original format (usually .m4a or .webm) instead?",
        "dlg.exists.title": "File already exists",
        "dlg.exists": "A file named \"{name}\" already exists in this folder.\n\nReplace it?",
        "dlg.blocking_file": "There is a file named \"{name}\" that prevents creating the loose-files "
                             "folder. Rename it or untick that option.",
        "dlg.low_space.title": "Low disk space",
        "dlg.low_space": "Only {mb} MB free on this drive. The download may fail halfway.\n\nContinue anyway?",
        "dlg.failed.title": "Could not finish",
        "dlg.done.title": "Done",
        "dlg.done_warnings.title": "Done with warnings",
        "dlg.done_single": "Song downloaded!\n\nFile saved to:\n{path}",
        "dlg.done_all": "All {n} song(s) were downloaded!\n\nFile saved to:\n{path}",
        "dlg.done_partial": "{ok} of {total} song(s) were downloaded and saved to:\n{path}\n\n"
                            "{bad} could not be downloaded:\n{list}{more}",
        "dlg.and_more": "\n... and {n} more.",
        "dlg.wait_download": "Wait for the current download to finish before updating.",
        "dlg.update.title": "Update yt-dlp",
        "dlg.update_dev": "You are running TocaZip from Python.\nTo update, run in a terminal:\n\n"
                          "    pip install -U yt-dlp",
        "dlg.update_done": "yt-dlp {v} was downloaded to the TocaZip folder.\n\n"
                           "It takes effect when the program is reopened. Close now?",
        "dlg.update_latest": "You already have the latest version ({v}).",
        "dlg.quit_running": "A download is in progress. Cancel it and quit?",
        "dlg.lang_busy": "Wait for the current download to finish before changing the language.",

        # ---------- status / log (GUI) ----------
        "st.failed": "Failed. See the reason below.",
        "st.cancelled": "Download cancelled. No file was created.",
        "st.cancelling": "Cancelling... waiting for the current song to stop.",
        "st.done_single": "Done: {name}",
        "st.done_zip": "Done: {ok} of {total} song(s) in the .zip file.",
        "st.checking_update": "Checking for yt-dlp updates...",
        "log.ytdlp_found": "yt-dlp {v}{origin} found.",
        "log.ytdlp_origin_update": " (updated by TocaZip)",
        "log.ytdlp_missing": "yt-dlp is NOT installed. Run in a terminal:  pip install -U yt-dlp",
        "log.ffmpeg_found": "ffmpeg found at: {path}",
        "log.ffmpeg_missing": "ffmpeg NOT found: only the \"original (no conversion)\" format will work. "
                              "Put ffmpeg and ffprobe in the TocaZip folder or see the README.",
        "log.deno_found": "deno found at: {path}",
        "log.deno_missing": "deno not found (optional for now; if YouTube starts requiring it, "
                            "put deno in the deno folder next to TocaZip).",
        "log.start_single": "Starting: a single song, format {fmt}, folder {folder}",
        "log.start_zip": "Starting: format {fmt}, destination {path}",
        "log.playlist_name_placeholder": "<playlist name>.zip",
        "log.cancel_requested": "Cancellation requested.",
        "log.error": "ERROR: {msg}",
        "log.cancelled": "Cancelled by the user. Temporary files removed.",
        "log.file_created": "File created: {path}",
        "log.file_saved": "File saved: {path}",
        "log.update_failed": "Failed to update yt-dlp: {msg}",
        "log.update_restart": "yt-dlp {v} downloaded. Restart TocaZip to use it.",
        "log.update_latest": "yt-dlp is already up to date ({v}).",
        "log.warning": "Warning: {msg}",

        # ---------- validation (core) ----------
        "val.playlist_empty": "Paste the playlist URL in the field above.",
        "val.url_invalid": "The URL is not valid. Copy it again from the browser.",
        "val.not_youtube_playlist": "The address \"{host}\" is not from YouTube.\n"
                                    "Use a link like https://www.youtube.com/playlist?list=...",
        "val.no_list": "The URL does not contain a playlist (\"list=\" parameter).\n"
                       "It looks like a single-video link: choose the \"A single song\" mode.",
        "val.personal_list": "Personal playlists (\"Watch later\", \"Liked videos\") are private "
                             "and cannot be downloaded.",
        "val.list_id_bad": "The playlist id \"{id}\" looks incomplete or corrupted. Copy the URL again.",
        "val.mix": "This link is an automatic YouTube \"Mix\", which is not a fixed playlist and cannot "
                   "be downloaded completely.\nUse a public playlist created by a user or channel.",
        "val.song_empty": "Paste the song link in the field above.",
        "val.not_youtube_video": "The address \"{host}\" is not from YouTube.\n"
                                 "Use a link like https://www.youtube.com/watch?v=... or https://youtu.be/...",
        "val.is_playlist": "This link is a playlist, not a song.\n"
                           "Choose the \"A playlist\" or \"Multiple links\" mode at the top.",
        "val.no_video_id": "Could not find the video id in this link. Open the song on YouTube and copy "
                           "the address again.",
        "val.links_empty": "Paste at least one link (one per line).",
        "val.links_item": "• Link {i} ({link}): {msg}",
        "val.links_more": "\n... and {n} more invalid link(s).",
        "val.links_bad": "{bad} of {total} link(s) are not valid:\n\n{list}{more}\n\n"
                         "Fix or remove these links and try again.",
        "val.name_empty": "Enter a name for the .zip file.",
        "val.name_chars": "The file name contains characters that are not allowed: {chars}\n"
                          "Avoid the characters  {forbidden}",
        "val.invisible": "(invisible)",
        "val.name_dot": "The file name cannot end with a dot.",
        "val.name_reserved": "\"{name}\" is a reserved system name. Choose another one.",
        "val.name_long": "The file name is too long (150 characters max).",
        "val.folder_empty": "Choose the folder where the files will be saved.",
        "val.folder_is_file": "\"{path}\" is a file, not a folder.",
        "val.folder_create": "Could not create the folder \"{path}\":\n{error}",
        "val.folder_write": "No permission to write to \"{path}\".\n"
                            "Choose another folder (for example Downloads or Music).",

        # ---------- yt-dlp update (core) ----------
        "upd.no_write": "Cannot write to \"{path}\".\nPut the TocaZip folder somewhere writable "
                        "(USB drive, Documents, Desktop) and try again.",
        "upd.checking": "Checking the latest yt-dlp version...",
        "upd.no_package": "Could not find the new version's package on PyPI. Try again later.",
        "upd.downloading": "Downloading yt-dlp {v}...",
        "upd.corrupted": "The downloaded file is corrupted. Try again.",

        # ---------- yt-dlp errors (core) ----------
        "err.private": "Private video: the owner restricted access.",
        "err.unavailable": "Video unavailable or removed from YouTube.",
        "err.age": "Age-restricted video (requires a YouTube login).",
        "err.bot": "YouTube asked for an anti-bot check. Wait a few minutes and try again, "
                   "or click \"Update yt-dlp\".",
        "err.geo": "Video blocked in your country.",
        "err.members": "Channel members-only video.",
        "err.premiere": "Premiere/live stream has not started yet.",
        "err.copyright": "Video blocked for copyright reasons.",
        "err.playlist_missing": "The playlist does not exist, was deleted or is private. Make sure it is "
                                "\"Public\" or \"Unlisted\".",
        "err.403": "YouTube refused the download (error 403). This is usually fixed by clicking "
                   "\"Update yt-dlp\" and reopening TocaZip.",
        "err.429": "Too many requests in a short time (error 429). Wait a few minutes and try again.",
        "err.dns": "No internet connection (the server could not be found).",
        "err.timeout": "The connection took too long to respond. Check your internet.",
        "err.connection": "The connection to YouTube dropped. Check your internet and try again.",
        "err.ssl": "SSL certificate error. Check the computer's date/time, or whether a proxy/antivirus "
                   "is intercepting the connection.",
        "err.ffmpeg": "ffmpeg was not found or failed to convert. Install ffmpeg or choose the "
                      "\"original (no conversion)\" format.",
        "err.disk": "Disk full: free some space and try again.",
        "err.permission": "No permission to write to the selected folder.",
        "err.js": "YouTube required a JavaScript runtime for this video. Put deno in the deno folder "
                  "next to TocaZip and reopen the program.",
        "err.format": "The requested audio format is not available for this video.",
        "err.unexpected": "Unexpected error: {msg}",
        "err.no_details": "no details",

        # ---------- download (core) ----------
        "dl.reading_playlist": "Reading the playlist...",
        "dl.querying_playlist": "Fetching the playlist from YouTube...",
        "dl.playlist_empty": "The playlist was found, but it is empty or all its videos are hidden/unavailable.",
        "dl.downloading_pct": "Downloading... {pct}%  {speed}",
        "dl.converting": "Converting...",
        "dl.finishing": "Finishing...",
        "dl.creating_zip": "Creating the .zip file...",
        "dl.compressing": "Compressing {n} file(s)...",
        "dl.compressing_n": "Compressing {i}/{n}",
        "dl.links_received": "{n} link(s) received: {songs} song(s) and {playlists} playlist(s).",
        "dl.duplicate": "Duplicate, skipped: {title}",
        "dl.playlist_added": "Playlist \"{title}\": {n} video(s) added.",
        "dl.playlist_failed": "✗ Playlist {url} — {msg}",
        "dl.playlist_label": "Playlist {url}",
        "dl.links_nothing": "None of the links produced songs to download. See the reasons in the log.",
        "dl.playlist_found": "Playlist: \"{title}\" — {n} video(s) found.",
        "dl.zip_renamed": "\"{old}\" already exists in the folder; the new one will be saved as \"{new}\".",
        "dl.zip_name": "The file will be saved as \"{name}\".",
        "dl.low_space": "Warning: low free space ({free} MB). Estimated need: ~{need} MB.",
        "dl.getting_title": "getting title...",
        "dl.preparing": "Preparing...",
        "dl.private": "Private video.",
        "dl.deleted": "Deleted video.",
        "dl.no_file": "The download finished, but no file was created.",
        "dl.no_file_short": "no file was created.",
        "dl.none_downloaded": "No song could be downloaded. See the reasons in the log below.",
        "dl.loose_kept": "Loose files kept in: {path}",
        "dl.downloading_song": "Downloading the song...",
        "dl.querying_song": "Fetching the song from YouTube...",
        "dl.file_renamed": "\"{old}\" already exists in the folder; saved as \"{new}\".",
    },

    "pt": {
        "app.subtitle": "Músicas e playlists do YouTube, uma a uma ou todas num .zip",
        "app.language": "Idioma:",

        "mode.label": "Baixar:",
        "mode.playlist": "Uma playlist",
        "mode.single": "Uma música",
        "mode.links": "Vários links",
        "mode.playlist.url": "URL da playlist:",
        "mode.playlist.hint": "Ex.: https://www.youtube.com/playlist?list=PL...  →  gera um .zip",
        "mode.playlist.button": "⬇  Baixar playlist",
        "mode.playlist.status": "Pronto. Cole a URL de uma playlist pública.",
        "mode.single.url": "Link da música:",
        "mode.single.hint": "Ex.: https://www.youtube.com/watch?v=...  ou  https://youtu.be/...  →  "
                            "salva o arquivo de áudio direto na pasta",
        "mode.single.button": "⬇  Baixar música",
        "mode.single.status": "Pronto. Cole o link de uma música.",
        "mode.links.url": "Links:",
        "mode.links.hint": "Um link por linha: músicas e/ou playlists. Repetidos são ignorados  →  gera um .zip",
        "mode.links.button": "⬇  Baixar tudo",
        "mode.links.status": "Pronto. Cole os links, um por linha.",

        "form.paste": "Colar",
        "form.clear": "Limpar",
        "form.zip_name": "Nome do .zip:",
        "form.use_title": "Usar o nome da playlist",
        "form.use_title_hint": "(será usado o título da playlist)",
        "form.save_to": "Salvar em:",
        "form.browse": "Procurar...",
        "form.where_to_save": "Onde salvar?",
        "form.options": "Opções",
        "form.format": "Formato:",
        "form.quality": "Qualidade:",
        "form.number": "Numerar as faixas na ordem (01 - , 02 - ...)",
        "form.keep": "Manter também uma pasta com os arquivos soltos",
        "form.cancel": "Cancelar",
        "form.open_folder": "Abrir pasta",
        "form.update": "Atualizar yt-dlp",
        "form.total": "Total:",
        "form.current": "Música atual:",
        "form.log": "Registro",
        "form.tuning": "Afinação (Lá):",
        "form.tuning_hint": "Muda o tom sem mudar a velocidade. 440 Hz deixa a música como está.",
        "form.check_updates": "Verificar novas versões do TocaZip ao abrir",
        "tune.default": "440 Hz (padrão)",
        "dlg.app_update.title": "Nova versão do TocaZip",
        "dlg.app_update": "O TocaZip {v} está disponível (você tem a {atual}).\n\nAbrir a página de download?\n\n{notes}",
        "log.app_update": "TocaZip {v} disponível: {url}",
        "form.links_count": "{n} link(s)",
        "form.links_count_bad": "{ok} válido(s), {bad} inválido(s)",

        "fmt.original": "original (sem conversão)",
        "q.320": "320 kbps (máxima)",
        "q.256": "256 kbps",
        "q.192": "192 kbps (recomendada)",
        "q.128": "128 kbps (arquivos menores)",

        "dlg.clipboard_empty": "A área de transferência está vazia.",
        "dlg.folder_missing": "A pasta escolhida ainda não existe.",
        "dlg.folder_open_error": "Não foi possível abrir a pasta:\n{error}",
        "dlg.ytdlp_missing.title": "yt-dlp não instalado",
        "dlg.ytdlp_missing": "Este programa usa a biblioteca yt-dlp para acessar o YouTube.\n\n"
                             "Instale com o comando:\n    pip install -U yt-dlp\n\nDepois, abra o programa novamente.",
        "dlg.invalid_link": "Link inválido",
        "dlg.invalid_links": "Links inválidos",
        "dlg.invalid_name": "Nome do arquivo inválido",
        "dlg.invalid_name_tip": "Dica: marque \"Usar o nome da playlist\" para o nome ser escolhido automaticamente.",
        "dlg.invalid_folder": "Pasta inválida",
        "dlg.no_ffmpeg.title": "ffmpeg não encontrado",
        "dlg.no_ffmpeg": "Para converter para {fmt} é preciso ter o ffmpeg, e ele não foi encontrado "
                         "neste computador.\n\nDeseja baixar no formato original (geralmente .m4a ou .webm) em vez disso?",
        "dlg.exists.title": "Arquivo já existe",
        "dlg.exists": "Já existe um arquivo chamado \"{name}\" nessa pasta.\n\nDeseja substituí-lo?",
        "dlg.blocking_file": "Existe um arquivo chamado \"{name}\" que impede criar a pasta dos arquivos "
                             "soltos. Renomeie-o ou desmarque essa opção.",
        "dlg.low_space.title": "Pouco espaço em disco",
        "dlg.low_space": "Restam apenas {mb} MB livres nessa unidade. O download pode falhar no meio.\n\n"
                         "Continuar mesmo assim?",
        "dlg.failed.title": "Não foi possível concluir",
        "dlg.done.title": "Concluído",
        "dlg.done_warnings.title": "Concluído com avisos",
        "dlg.done_single": "Música baixada!\n\nArquivo salvo em:\n{path}",
        "dlg.done_all": "Todas as {n} música(s) foram baixadas!\n\nArquivo salvo em:\n{path}",
        "dlg.done_partial": "{ok} de {total} música(s) foram baixadas e salvas em:\n{path}\n\n"
                            "{bad} não puderam ser baixadas:\n{list}{more}",
        "dlg.and_more": "\n... e mais {n}.",
        "dlg.wait_download": "Espere o download atual terminar para atualizar.",
        "dlg.update.title": "Atualizar yt-dlp",
        "dlg.update_dev": "Você está rodando o TocaZip pelo Python.\nPara atualizar, use no terminal:\n\n"
                          "    pip install -U yt-dlp",
        "dlg.update_done": "yt-dlp {v} baixado para a pasta do TocaZip.\n\n"
                           "Ele passa a valer quando o programa for reaberto. Fechar agora?",
        "dlg.update_latest": "Você já tem a versão mais recente ({v}).",
        "dlg.quit_running": "Um download está em andamento. Deseja cancelar e sair?",
        "dlg.lang_busy": "Espere o download atual terminar para trocar o idioma.",

        "st.failed": "Falhou. Veja o motivo abaixo.",
        "st.cancelled": "Download cancelado. Nenhum arquivo foi criado.",
        "st.cancelling": "Cancelando... aguarde a música atual ser interrompida.",
        "st.done_single": "Concluído: {name}",
        "st.done_zip": "Concluído: {ok} de {total} música(s) no arquivo .zip.",
        "st.checking_update": "Verificando atualizações do yt-dlp...",
        "log.ytdlp_found": "yt-dlp {v}{origin} encontrado.",
        "log.ytdlp_origin_update": " (atualizado pelo TocaZip)",
        "log.ytdlp_missing": "yt-dlp NÃO está instalado. Rode no terminal:  pip install -U yt-dlp",
        "log.ffmpeg_found": "ffmpeg encontrado em: {path}",
        "log.ffmpeg_missing": "ffmpeg NÃO encontrado: só o formato \"original (sem conversão)\" vai funcionar. "
                              "Coloque o ffmpeg e o ffprobe na pasta do TocaZip ou veja o README.",
        "log.deno_found": "deno encontrado em: {path}",
        "log.deno_missing": "deno não encontrado (hoje é opcional; se o YouTube passar a exigir, "
                            "coloque o deno na pasta deno ao lado do TocaZip).",
        "log.start_single": "Iniciando: uma música, formato {fmt}, pasta {folder}",
        "log.start_zip": "Iniciando: formato {fmt}, destino {path}",
        "log.playlist_name_placeholder": "<nome da playlist>.zip",
        "log.cancel_requested": "Cancelamento solicitado.",
        "log.error": "ERRO: {msg}",
        "log.cancelled": "Cancelado pelo usuário. Arquivos temporários removidos.",
        "log.file_created": "Arquivo criado: {path}",
        "log.file_saved": "Arquivo salvo: {path}",
        "log.update_failed": "Falha ao atualizar o yt-dlp: {msg}",
        "log.update_restart": "yt-dlp {v} baixado. Reinicie o TocaZip para usar.",
        "log.update_latest": "O yt-dlp já está na versão mais recente ({v}).",
        "log.warning": "Aviso: {msg}",

        "val.playlist_empty": "Cole a URL da playlist no campo indicado.",
        "val.url_invalid": "A URL informada não é válida. Copie-a novamente do navegador.",
        "val.not_youtube_playlist": "O endereço \"{host}\" não é do YouTube.\n"
                                    "Use um link do tipo https://www.youtube.com/playlist?list=...",
        "val.no_list": "A URL não contém uma playlist (parâmetro \"list=\").\n"
                       "Parece ser o link de uma única música: escolha o modo \"Uma música\".",
        "val.personal_list": "Playlists pessoais (\"Assistir mais tarde\", \"Vídeos curtidos\") são "
                             "privadas e não podem ser baixadas.",
        "val.list_id_bad": "O identificador da playlist \"{id}\" parece incompleto ou corrompido. "
                           "Copie a URL novamente.",
        "val.mix": "Este link é de um \"Mix\" gerado automaticamente pelo YouTube, que não é uma playlist "
                   "fixa e não pode ser baixado por completo.\nUse uma playlist pública criada por um "
                   "usuário ou canal.",
        "val.song_empty": "Cole o link da música no campo indicado.",
        "val.not_youtube_video": "O endereço \"{host}\" não é do YouTube.\n"
                                 "Use um link do tipo https://www.youtube.com/watch?v=... ou https://youtu.be/...",
        "val.is_playlist": "Este link é de uma playlist, não de uma música.\n"
                           "Escolha o modo \"Uma playlist\" ou \"Vários links\" lá em cima.",
        "val.no_video_id": "Não encontrei o identificador do vídeo nesse link. Abra a música no YouTube "
                           "e copie o endereço novamente.",
        "val.links_empty": "Cole pelo menos um link (um por linha).",
        "val.links_item": "• Link {i} ({link}): {msg}",
        "val.links_more": "\n... e mais {n} link(s) com problema.",
        "val.links_bad": "{bad} de {total} link(s) não são válidos:\n\n{list}{more}\n\n"
                         "Corrija ou apague esses links e tente de novo.",
        "val.name_empty": "Informe um nome para o arquivo .zip.",
        "val.name_chars": "O nome do arquivo contém caracteres não permitidos: {chars}\n"
                          "Evite os caracteres  {forbidden}",
        "val.invisible": "(invisível)",
        "val.name_dot": "O nome do arquivo não pode terminar com ponto.",
        "val.name_reserved": "\"{name}\" é um nome reservado do sistema. Escolha outro.",
        "val.name_long": "O nome do arquivo é muito longo (máximo de 150 caracteres).",
        "val.folder_empty": "Escolha a pasta onde os arquivos serão salvos.",
        "val.folder_is_file": "\"{path}\" é um arquivo, não uma pasta.",
        "val.folder_create": "Não foi possível criar a pasta \"{path}\":\n{error}",
        "val.folder_write": "Sem permissão para gravar em \"{path}\".\n"
                            "Escolha outra pasta (por exemplo, Downloads ou Música).",

        "upd.no_write": "Não é possível gravar em \"{path}\".\nColoque a pasta do TocaZip num local com "
                        "permissão de escrita (pen drive, Documentos, Área de Trabalho) e tente de novo.",
        "upd.checking": "Consultando a versão mais recente do yt-dlp...",
        "upd.no_package": "Não encontrei o pacote da nova versão no PyPI. Tente mais tarde.",
        "upd.downloading": "Baixando yt-dlp {v}...",
        "upd.corrupted": "O arquivo baixado está corrompido. Tente de novo.",

        "err.private": "Vídeo privado: o dono restringiu o acesso.",
        "err.unavailable": "Vídeo indisponível ou removido do YouTube.",
        "err.age": "Vídeo com restrição de idade (exige login no YouTube).",
        "err.bot": "O YouTube pediu verificação anti-robô. Espere alguns minutos e tente de novo, "
                   "ou clique em \"Atualizar yt-dlp\".",
        "err.geo": "Vídeo bloqueado no seu país.",
        "err.members": "Vídeo exclusivo para membros do canal.",
        "err.premiere": "Estreia/transmissão ao vivo ainda não começou.",
        "err.copyright": "Vídeo bloqueado por direitos autorais.",
        "err.playlist_missing": "A playlist não existe, foi excluída ou é privada. Confira se ela está como "
                                "\"Pública\" ou \"Não listada\".",
        "err.403": "O YouTube recusou o download (erro 403). Normalmente isso se resolve clicando em "
                   "\"Atualizar yt-dlp\" e reabrindo o TocaZip.",
        "err.429": "Muitas requisições em pouco tempo (erro 429). Aguarde alguns minutos e tente novamente.",
        "err.dns": "Sem conexão com a internet (não foi possível encontrar o servidor).",
        "err.timeout": "A conexão demorou demais para responder. Verifique sua internet.",
        "err.connection": "A conexão com o YouTube caiu. Verifique sua internet e tente de novo.",
        "err.ssl": "Erro de certificado SSL. Verifique a data/hora do computador ou se há proxy/antivírus "
                   "interceptando a conexão.",
        "err.ffmpeg": "O ffmpeg não foi encontrado ou falhou na conversão. Instale o ffmpeg ou escolha o "
                      "formato \"original (sem conversão)\".",
        "err.disk": "Disco cheio: libere espaço e tente novamente.",
        "err.permission": "Sem permissão para gravar na pasta escolhida.",
        "err.js": "O YouTube exigiu um interpretador JavaScript para este vídeo. Coloque o deno na pasta "
                  "deno ao lado do TocaZip e reabra o programa.",
        "err.format": "O formato de áudio pedido não está disponível para este vídeo.",
        "err.unexpected": "Erro inesperado: {msg}",
        "err.no_details": "sem detalhes",

        "dl.reading_playlist": "Lendo a playlist...",
        "dl.querying_playlist": "Consultando a playlist no YouTube...",
        "dl.playlist_empty": "A playlist foi encontrada, mas está vazia ou todos os vídeos estão ocultos/indisponíveis.",
        "dl.downloading_pct": "Baixando... {pct}%  {speed}",
        "dl.converting": "Convertendo...",
        "dl.finishing": "Finalizando...",
        "dl.creating_zip": "Criando o arquivo .zip...",
        "dl.compressing": "Compactando {n} arquivo(s)...",
        "dl.compressing_n": "Compactando {i}/{n}",
        "dl.links_received": "{n} link(s) recebidos: {songs} música(s) e {playlists} playlist(s).",
        "dl.duplicate": "Repetida, ignorada: {title}",
        "dl.playlist_added": "Playlist \"{title}\": {n} vídeo(s) adicionados.",
        "dl.playlist_failed": "✗ Playlist {url} — {msg}",
        "dl.playlist_label": "Playlist {url}",
        "dl.links_nothing": "Nenhum dos links resultou em músicas para baixar. Veja os motivos no registro.",
        "dl.playlist_found": "Playlist: \"{title}\" — {n} vídeo(s) encontrados.",
        "dl.zip_renamed": "Já existe \"{old}\" na pasta; o novo será salvo como \"{new}\".",
        "dl.zip_name": "O arquivo será salvo como \"{name}\".",
        "dl.low_space": "Atenção: pouco espaço livre ({free} MB). Estimativa necessária: ~{need} MB.",
        "dl.getting_title": "obtendo título...",
        "dl.preparing": "Preparando...",
        "dl.private": "Vídeo privado.",
        "dl.deleted": "Vídeo excluído.",
        "dl.no_file": "O download terminou, mas nenhum arquivo foi gerado.",
        "dl.no_file_short": "nenhum arquivo gerado.",
        "dl.none_downloaded": "Nenhuma música pôde ser baixada. Veja os motivos no registro abaixo.",
        "dl.loose_kept": "Arquivos soltos mantidos em: {path}",
        "dl.downloading_song": "Baixando a música...",
        "dl.querying_song": "Consultando a música no YouTube...",
        "dl.file_renamed": "Já existe \"{old}\" na pasta; salvo como \"{new}\".",
    },
}
