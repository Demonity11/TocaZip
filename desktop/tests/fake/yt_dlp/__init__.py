"""Minimal stand-in for yt_dlp used by the tests (no network access)."""
import re

TITLES = {"aaaaaaaaaaa": "Song A", "ccccccccccc": "Song C/x", "eeeeeeeeeee": "Song E"}


class DownloadError(Exception):
    pass


class YoutubeDL:
    def __init__(self, opts):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def extract_info(self, url, download=False):
        if not download:
            if "PLbrokenxxxxxxxx" in url:
                raise DownloadError("ERROR: [youtube:tab] The playlist does not exist")
            if "PLsecondxxxxxxxx" in url:
                return {"title": "Second", "entries": [
                    {"id": "eeeeeeeeeee", "title": "Song E", "url": "https://www.youtube.com/watch?v=eeeeeeeeeee"},
                    {"id": "aaaaaaaaaaa", "title": "Song A", "url": "https://www.youtube.com/watch?v=aaaaaaaaaaa"},
                ]}
            return {"title": "Rock: 80s/90s?", "entries": [
                {"id": "aaaaaaaaaaa", "title": "Song A", "url": "https://www.youtube.com/watch?v=aaaaaaaaaaa"},
                {"id": "bbbbbbbbbbb", "title": "[Private video]"},
                {"id": "ccccccccccc", "title": "Song C/x", "url": "ccccccccccc"},
                {"id": "ddddddddddd", "title": "Error403"},
            ]}
        vid = re.search(r"([A-Za-z0-9_-]{11})$", url).group(1)
        if vid.startswith("ddd"):
            raise DownloadError("WARNING: noise\nERROR: [youtube] ddddddddddd: HTTP Error 403: Forbidden")
        for hook in self.opts["progress_hooks"]:
            hook({"status": "downloading", "downloaded_bytes": 50, "total_bytes": 100, "speed": 1e6})
            hook({"status": "finished"})
        title = TITLES[vid]
        path = self.opts["outtmpl"].replace("%(title)s", title.replace("/", "_")).replace("%(ext)s", "mp3")
        with open(path, "wb") as f:
            f.write(b"x" * 1000)
        with open(path[:-3] + "jpg", "wb") as f:
            f.write(b"j")
        return {"title": title}
