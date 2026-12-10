"""
Builds the portable TocaZip folder for the current OS (Windows or Linux) and
packs it into a release archive. Used by the GitHub release workflow and
usable locally:

    pip install -r requirements-dev.txt
    python build.py                 # -> dist/TocaZip-<version>-<os>-x64.(zip|tar.gz)
    python build.py --no-tools      # skip downloading ffmpeg/deno

The resulting folder contains TocaZip(.exe), _internal/, ffmpeg/, deno/.
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(AQUI, "dist")
SAIDA = os.path.join(DIST, "TocaZip")
CACHE = os.path.join(AQUI, "cache")
WINDOWS = sys.platform.startswith("win")

FERRAMENTAS = {
    "windows": {
        "ffmpeg": "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/"
                  "ffmpeg-master-latest-win64-gpl-shared.zip",
        "deno": "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip",
    },
    "linux": {
        "ffmpeg": "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/"
                  "ffmpeg-master-latest-linux64-gpl.tar.xz",
        "deno": "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-unknown-linux-gnu.zip",
    },
}


def versao_do_app() -> str:
    try:
        with open(os.path.join(AQUI, "..", "VERSION"), encoding="utf-8") as f:
            return f.read().strip() or "0.0.0"
    except OSError:
        return "0.0.0"


def baixar(url: str, nome: str) -> str:
    os.makedirs(CACHE, exist_ok=True)
    destino = os.path.join(CACHE, nome)
    if os.path.exists(destino):
        print(f"  using cached {nome}")
        return destino
    print(f"  downloading {url}")
    parcial = destino + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "TocaZip-build"})
    with urllib.request.urlopen(req, timeout=300) as r, open(parcial, "wb") as f:
        shutil.copyfileobj(r, f)
    os.replace(parcial, destino)
    return destino


def extrair(arquivo: str, pasta: str) -> None:
    shutil.rmtree(pasta, ignore_errors=True)
    os.makedirs(pasta)
    if arquivo.endswith(".zip"):
        with zipfile.ZipFile(arquivo) as z:
            z.extractall(pasta)
    else:
        with tarfile.open(arquivo) as t:
            t.extractall(pasta, filter="data") if hasattr(tarfile, "data_filter") else t.extractall(pasta)


def incluir_ferramentas(so: str) -> None:
    urls = FERRAMENTAS[so]

    print("[3/5] Adding ffmpeg...")
    arq = baixar(urls["ffmpeg"], os.path.basename(urls["ffmpeg"]))
    tmp = os.path.join(CACHE, "ffmpeg_x")
    extrair(arq, tmp)
    bin_origem = next(os.path.join(r, d) for r, ds, _ in os.walk(tmp) for d in ds if d == "bin")
    bin_destino = os.path.join(SAIDA, "ffmpeg", "bin")
    shutil.copytree(bin_origem, bin_destino, dirs_exist_ok=True)
    if not WINDOWS:
        for f in os.listdir(bin_destino):
            os.chmod(os.path.join(bin_destino, f), 0o755)

    print("[4/5] Adding Deno...")
    arq = baixar(urls["deno"], os.path.basename(urls["deno"]))
    extrair(arq, os.path.join(SAIDA, "deno"))
    if not WINDOWS:
        os.chmod(os.path.join(SAIDA, "deno", "deno"), 0o755)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", help="version (default: the VERSION file at the repository root)")
    ap.add_argument("--no-tools", action="store_true", help="do not bundle ffmpeg and deno")
    args = ap.parse_args()

    so = "windows" if WINDOWS else "linux" if sys.platform.startswith("linux") else None
    if so is None:
        sys.exit("build.py supports Windows and Linux only.")
    versao = (args.version or versao_do_app()).lstrip("v")
    arquitetura = "x64" if platform.machine().lower() in ("amd64", "x86_64") else platform.machine().lower()

    print("[1/5] Recording the bundled yt-dlp version...")
    from yt_dlp.version import __version__ as versao_ytdlp
    arq_versao = os.path.join(AQUI, "versao_ytdlp.txt")
    with open(arq_versao, "w", encoding="utf-8") as f:
        f.write(versao_ytdlp)
    arq_versao_app = os.path.join(AQUI, "versao_app.txt")
    with open(arq_versao_app, "w", encoding="utf-8") as f:
        f.write(versao)

    print("[2/5] Running PyInstaller...")
    import base64
    from icone_dados import ICO_B64
    arq_icone = os.path.join(AQUI, "tocazip.ico")
    with open(arq_icone, "wb") as f:
        f.write(base64.b64decode("".join(ICO_B64.split())))
    sep = os.pathsep
    cmd = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed",
        "--name", "TocaZip",
        "--add-data", f"versao_ytdlp.txt{sep}.",
        "--add-data", f"versao_app.txt{sep}.",
        "--collect-submodules", "yt_dlp",
    ]
    if WINDOWS:
        cmd += ["--icon", arq_icone]
    try:
        import yt_dlp_ejs  # noqa: F401  (JavaScript challenge solver used with Deno)
        cmd += ["--collect-all", "yt_dlp_ejs"]
    except ImportError:
        pass
    cmd.append("tocazip.py")
    subprocess.run(cmd, cwd=AQUI, check=True)

    if not args.no_tools:
        incluir_ferramentas(so)

    print("[5/5] Packing...")
    for doc in ("README.md", "LICENSE", "THIRD_PARTY_NOTICES.md"):
        origem = os.path.join(AQUI, "..", doc)
        if os.path.exists(origem):
            shutil.copy(origem, SAIDA)
    nome = f"TocaZip-{versao}-{so}-{arquitetura}"
    if WINDOWS:
        arquivo = shutil.make_archive(os.path.join(DIST, nome), "zip", DIST, "TocaZip")
    else:
        arquivo = shutil.make_archive(os.path.join(DIST, nome), "gztar", DIST, "TocaZip")
    for lixo in (os.path.join(AQUI, "build"), os.path.join(AQUI, "TocaZip.spec"), arq_versao, arq_versao_app, arq_icone):
        if os.path.isdir(lixo):
            shutil.rmtree(lixo, ignore_errors=True)
        elif os.path.exists(lixo):
            os.remove(lixo)
    print(f"\nDone: {arquivo}")


if __name__ == "__main__":
    main()
