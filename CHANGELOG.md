# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-10

First public release.

### Added
- Three download modes: **Playlist** (→ .zip), **Single song** (→ audio file) and **Multiple links** (→ .zip, songs and/or playlists, duplicates skipped).
- Formats: mp3, m4a, opus, flac, wav or original; selectable bitrate; embedded title, artist and cover art.
- Track numbering in playlist order and optional loose-files folder next to the .zip.
- Clear error messages for private, removed, age-restricted and region-blocked videos; a failed song never stops the rest.
- **English and Portuguese** interface, switchable inside the app.
- One-click **Update yt-dlp** button.
- **Windows** and **Linux**: fully portable folder with ffmpeg and Deno included, settings stored next to the program.
- **Android**: share a link from the YouTube app straight to TocaZip, background downloads with progress notification, save to `Download/TocaZip` or any folder (including SD card).
