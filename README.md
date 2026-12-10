<p align="center">
  <img src="docs/icon.svg" width="120" alt="TocaZip icon">
</p>

<h1 align="center">TocaZip</h1>

<p align="center">
  <b>Download songs and playlists from YouTube, one by one or all in a single .zip.</b><br>
  Windows · Linux · Android — English &amp; Português
</p>

<p align="center">
  <a href="https://github.com/Demonity11/TocaZip/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/Demonity11/TocaZip?label=download&color=d6336c"></a>
  <a href="https://github.com/Demonity11/TocaZip/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Demonity11/TocaZip/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue"></a>
</p>

<p align="center"><a href="#português">🇧🇷 Leia em português</a></p>

---

## Features

- **Three modes**
  - **Playlist**: paste a playlist link and get a `.zip` with every song, in order, named after the playlist (or a name you choose).
  - **Single song**: paste a song link and the audio file is saved straight to your folder.
  - **Multiple links**: paste many links, songs and/or playlists, one per line, and get a single `.zip` with the name you choose. Duplicates are skipped.
- **Formats**: mp3, m4a, opus, flac, wav, or the original audio. You can choose the bitrate, and title, artist and cover art are embedded.
- **Tuning**: re-tune songs from the standard A = 440 Hz to 432, 435, 438, 442, 444 or 446 Hz to play along with your instrument. The pitch changes, the speed stays the same.
- **Track numbering** (`01 - `, `02 - `…) and an optional folder with the loose files next to the `.zip`.
- **Clear error messages**: private, removed, age-restricted or region-blocked videos are explained, and a failed song never stops the others.
- **Update yt-dlp** button: when YouTube changes something, one click fixes most errors.
- **Update notifications**: when a new TocaZip is released, the app tells you. On Android it downloads and installs the update for you.
- **English and Portuguese**: switch at any time inside the app.
- **Desktop**: a fully portable folder. No installation needed, ffmpeg and Deno are included, and settings are stored next to the program.
- **Android**:
  - Share a link from the YouTube app straight to TocaZip.
  - Downloads keep going in the background, with a progress notification.
  - Files are saved to `Download/TocaZip` or any folder you pick, including an SD card.

## Installation

Go to the **[latest release](https://github.com/Demonity11/TocaZip/releases/latest)** and download the file for your device.

### Windows 10 / 11

1. Download `TocaZip-<version>-windows-x64.zip`.
2. Right-click it → **Extract All…**, and pick any folder (Desktop, Documents, a USB drive…).
3. Open the extracted `TocaZip` folder and double-click **`TocaZip.exe`**.

> The first time, Windows SmartScreen may say *"Windows protected your PC"*, because the app is not code-signed. Click **More info → Run anyway**.
>
> Keep the whole folder together: `TocaZip.exe` needs the `_internal`, `ffmpeg` and `deno` folders next to it. To uninstall, delete the folder.

### Linux (64-bit)

```bash
tar -xzf TocaZip-<version>-linux-x64.tar.gz
./TocaZip/TocaZip
```

Everything it needs is inside the folder (Python, Tk, ffmpeg, Deno). It works on most distributions from 2022 onwards.

### Android 7 or newer

1. On your phone, download **`TocaZip-<version>-android-arm64-v8a.apk`**. That file fits almost every phone from 2017 onwards.
   - For very old 32-bit phones, use `armeabi-v7a`.
   - If unsure, use `universal`, which works everywhere but is bigger.
2. Open it and allow **"Install unknown apps"** when Android asks.
3. If Play Protect warns about an unknown developer, tap **More details → Install anyway**.

> TocaZip is not on the Play Store, because Google does not accept apps that download from YouTube. New versions install over the old one and keep your settings.

## How to use

1. Choose what to download: **Playlist**, **Single song** or **Multiple links**.
2. Paste the link, or links, with the **Paste** button.
3. For `.zip` modes, keep *Use the playlist name* ticked or type a name.
4. Choose the folder, format and quality, and press **Download**.

If a song fails, the log shows why and the rest keep downloading. A summary at the end lists anything that was skipped.

**On Android**, it is even easier. In the YouTube app, tap **Share → TocaZip**: the link is placed in the right mode automatically. If *"start downloading right away"* is ticked in Options, it downloads with no extra taps.

**Language**: use the *Language* selector (top right on desktop, `EN/PT` in the top bar on Android).

**Tuning**: in Options, pick the A4 reference (440 Hz is the standard and leaves the song untouched). It works with every format except *original*, because the audio has to be converted.

**Updates**: TocaZip checks for a new version each time it opens. On Android, tap **Update** in the dialog: the right APK for your phone is downloaded and the installer opens. The first time, Android asks you to allow TocaZip to install apps. On desktop, it opens the download page. You can turn this off in Options.

**Existing files are never overwritten**: a new file with the same name becomes `name (2)`. On desktop, TocaZip asks before replacing a `.zip` whose name you typed.

## Troubleshooting

| Message | What to do |
|---|---|
| *HTTP Error 403* / *"confirm you're not a bot"* | Click **Update yt-dlp** (on desktop, reopen the app afterwards). YouTube changes often. On Android this happens automatically: the app updates yt-dlp when it opens and retries blocked songs. |
| *Error 429 (too many requests)* | Wait a few minutes and try again. |
| *The playlist does not exist or is private* | The playlist must be **Public** or **Unlisted**. "Watch later", "Liked videos" and automatic "Mix" lists cannot be downloaded. |
| *Age-restricted / members-only video* | These videos require a YouTube login, which TocaZip does not use. |
| Windows: SmartScreen blocks the app | **More info → Run anyway** (the app is not code-signed). |
| Android: the download stops when the screen is off | Settings → Apps → TocaZip → Battery → **Unrestricted**. Some brands, like Xiaomi and Samsung, are aggressive here. |
| Android: no progress notification | Allow notifications for TocaZip. Downloads work without it. |
| Android: the app closed by itself | Open it again: a window shows the error details. Tap **Copy** and paste them in an [issue](https://github.com/Demonity11/TocaZip/issues/new/choose). |

Still stuck? [Open an issue](https://github.com/Demonity11/TocaZip/issues/new/choose) and paste the lines from the app's **Log** box.

## Building from source

The repository has two apps that share the same logic and the same translation keys:

```
desktop/   Python + Tkinter app (Windows, Linux)
android/   Kotlin + Jetpack Compose app
.github/   CI (tests on every push) and release workflow
```

### Desktop (Python 3.10+)

```bash
cd desktop
python -m pip install -r requirements-dev.txt
python tocazip.py                 # run from source (needs ffmpeg on PATH to convert)
python -m pytest tests            # tests (no internet needed: yt-dlp is mocked)
python build.py                   # portable package -> dist/TocaZip-<version>-<os>-x64.(zip|tar.gz)
```

`build.py` runs PyInstaller and downloads ffmpeg and Deno into the package. Use `--no-tools` to skip them. It runs on Windows and Linux.

### Android (JDK 17)

Open the `android/` folder in Android Studio, or use Gradle 8.14+:

```bash
gradle -p android testDebugUnitTest assembleDebug
# -> android/app/build/outputs/apk/debug/
```

The [youtubedl-android](https://github.com/yausername/youtubedl-android) library brings yt-dlp, Python, ffmpeg and QuickJS to the phone.

### Releases

1. Add a `## [1.1.0] - date` section to [CHANGELOG.md](CHANGELOG.md).
2. Change the [VERSION](VERSION) file to `1.1.0` and push to `main`. Pushing a tag `v1.1.0` or using *Actions → Release → Run workflow* also works.

GitHub Actions then tests and builds Windows, Linux and Android and publishes the release, with notes taken from the changelog. APKs are signed with the key stored in these repository **secrets** (*Settings → Secrets and variables → Actions*):

| Secret | Content |
|---|---|
| `ANDROID_KEYSTORE_BASE64` | the `.jks` file encoded in base64 |
| `ANDROID_KEYSTORE_PASSWORD` | keystore password |
| `ANDROID_KEY_ALIAS` | key alias |
| `ANDROID_KEY_PASSWORD` | key password |

Always sign with the same key: Android only installs an update over the old version if the signature matches.

### Adding a language

1. Add a new dictionary to `desktop/i18n.py` (`TEXTS`) and to `android/.../nucleo/I18n.kt` (`TEXTOS`), with the same keys.
2. Add the language to `LANGUAGES` / `IDIOMAS`.

The test suites fail if any key or `{placeholder}` is missing.

## License

TocaZip is released under the [MIT License](LICENSE). The packages also include third-party programs (yt-dlp, FFmpeg, Deno, Python…) under their own licenses, listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

**Disclaimer:** only download content you have the right to download. YouTube's Terms of Service restrict downloading outside its official apps. This project is not affiliated with YouTube or Google.

---

## Português

**TocaZip** baixa músicas e playlists do YouTube, uma a uma ou todas num único `.zip`. Funciona no Windows, no Linux e no Android, em português e inglês.

### Instalação

Entre na **[última versão](https://github.com/Demonity11/TocaZip/releases/latest)** e baixe o arquivo do seu aparelho.

**Windows 10 / 11**
1. Baixe `TocaZip-<versão>-windows-x64.zip`.
2. Clique com o botão direito → **Extrair tudo…**, e escolha qualquer pasta (Área de Trabalho, Documentos, pen drive…).
3. Abra a pasta `TocaZip` extraída e dê dois cliques em **`TocaZip.exe`**.

> Na primeira vez, o SmartScreen pode avisar *"O Windows protegeu o computador"*, porque o programa não tem assinatura digital. Clique em **Mais informações → Executar assim mesmo**.
>
> Mantenha a pasta inteira junta: o `TocaZip.exe` precisa das pastas `_internal`, `ffmpeg` e `deno` ao lado dele. Ele é **portátil**: não instala nada, guarda as configurações na própria pasta e funciona até de um pen drive. Para "desinstalar", basta apagar a pasta.

**Linux (64 bits)**
```bash
tar -xzf TocaZip-<versão>-linux-x64.tar.gz
./TocaZip/TocaZip
```

**Android 7 ou mais novo**
1. No celular, baixe **`TocaZip-<versão>-android-arm64-v8a.apk`**, que serve para quase todos os celulares de 2017 em diante.
   - Para celulares bem antigos, de 32 bits, use o `armeabi-v7a`.
   - Na dúvida, use o `universal`, que funciona em todos mas é maior.
2. Abra o arquivo e permita **"Instalar apps desconhecidos"** quando o Android pedir.
3. Se o Play Protect avisar sobre um "desenvolvedor desconhecido", toque em **Mais detalhes → Instalar assim mesmo**.

> O app não está na Play Store, porque o Google não aceita apps que baixam do YouTube. As versões novas instalam por cima da antiga, sem perder as configurações.

### Como usar

1. Escolha o modo: **Playlist** (gera um `.zip`), **Uma música** (salva o arquivo de áudio direto) ou **Vários links** (um por linha, músicas e/ou playlists, num `.zip` com o nome que você escolher; repetidos são ignorados).
2. Cole o link, ou os links, com o botão **Colar**.
3. Escolha a pasta, o formato (mp3, m4a, opus, flac, wav ou original) e a qualidade, e clique em **Baixar**.

**Afinação:** em Opções, escolha a referência do Lá: 432, 435, 438, 442, 444 ou 446 Hz. O padrão, 440 Hz, deixa a música como está. O tom muda e a velocidade não, o que serve para acompanhar um instrumento afinado diferente. A opção funciona em todos os formatos, menos no *original*, porque o áudio precisa ser convertido.

**Atualizações do app:** ao abrir, o TocaZip verifica se saiu uma versão nova.
- **Android:** toque em **Atualizar** e o app baixa o APK certo para o seu celular e abre o instalador. Na primeira vez, o Android pede para permitir que o TocaZip instale apps.
- **PC:** ele oferece abrir a página de download.
- Dá para desligar essa verificação em Opções.

Se uma música falhar (vídeo privado, removido, bloqueado no país…), o motivo aparece no registro e as outras continuam.

**No Android:** no app do YouTube, toque em **Compartilhar → TocaZip**, e o link já entra no modo certo. Com a opção *"começar a baixar na hora"* marcada, o download começa sozinho. Ele continua com o app minimizado ou a tela desligada, e os arquivos vão para `Download/TocaZip` ou para a pasta que você escolher.

**Idioma:** use o seletor *Idioma*, no canto superior direito no PC ou no botão `EN/PT` da barra superior no Android.

### Problemas comuns

| Mensagem | O que fazer |
|---|---|
| *Erro 403* / *"verificação anti-robô"* | Clique em **Atualizar yt-dlp** (no PC, reabra o programa depois). No Android isso é automático: o app atualiza o yt-dlp ao abrir e tenta de novo as músicas bloqueadas |
| *Erro 429* | Espere alguns minutos e tente de novo |
| *A playlist não existe ou é privada* | A playlist precisa estar como **Pública** ou **Não listada**. "Assistir mais tarde", "Vídeos curtidos" e "Mix" automáticos não podem ser baixados |
| Windows: SmartScreen bloqueia | **Mais informações → Executar assim mesmo** |
| Android: o download para com a tela apagada | Configurações → Apps → TocaZip → Bateria → **Sem restrições** |
| Android: o app fechou sozinho | Abra de novo: uma janela mostra os detalhes do erro. Toque em **Copiar** e cole numa [issue](https://github.com/Demonity11/TocaZip/issues/new/choose) |

### Como compilar (build)

**App de PC** (Python 3.10 ou mais novo):
```bash
cd desktop
python -m pip install -r requirements-dev.txt
python tocazip.py          # roda direto pelo código
python -m pytest tests     # testes (não precisam de internet)
python build.py            # gera o pacote portátil em dist/
```
O `build.py` roda o PyInstaller e baixa o ffmpeg e o Deno para dentro do pacote. Ele funciona no Windows e no Linux e substitui os antigos `.bat`/`.sh`.

**App Android** (JDK 17): abra a pasta `android/` no Android Studio, ou rode:
```bash
gradle -p android testDebugUnitTest assembleDebug
```

### Publicar uma versão nova

1. Escreva as novidades no [CHANGELOG.md](CHANGELOG.md), numa seção `## [1.1.0] - data`.
2. Mude o arquivo [VERSION](VERSION) para `1.1.0` e envie para a `main`. Também funciona enviar uma tag `v1.1.0` ou usar *Actions → Release → Run workflow*.
3. O GitHub Actions roda os testes, compila o Windows, o Linux e os APKs e publica a release sozinho, em uns 15 minutos.

Os APKs são assinados com a chave guardada nos **Segredos** do repositório (*Settings → Secrets and variables → Actions*): `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS` e `ANDROID_KEY_PASSWORD`. Use sempre a mesma chave, porque, sem ela, o Android não aceita instalar a atualização por cima.

### Licença

Código sob a [licença MIT](LICENSE). Os pacotes incluem programas de terceiros com licenças próprias, listados em [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Use o TocaZip só com conteúdo que você tem direito de baixar: os Termos de Serviço do YouTube restringem downloads fora dos apps oficiais.
