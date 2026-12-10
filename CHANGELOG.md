# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [1.1.0] - 2026-12-10

### Added
- **Tuning (A4 reference pitch):** choose 432, 435, 438, 442, 444 or 446 Hz instead of the standard 440 Hz. The pitch changes, the speed does not. Useful to play along with an instrument tuned differently. Available for every format except "original" (it needs the audio to be converted).
- **New-version check:** when TocaZip opens it asks GitHub for the latest release.
  - **Android:** tap **Update** and the app downloads the APK for your phone and opens the installer (your settings are kept).
  - **Windows/Linux:** TocaZip offers to open the download page.
  - Can be turned off in Options.

## [1.0.1] - 2026-12-10

### Fixed
- **Android: downloads failing with "error 403".** The app kept the old yt-dlp that comes inside the library, which YouTube blocks. Now it checks for a new yt-dlp automatically when it opens (at most every 12 hours), and if YouTube blocks a song during a download it updates yt-dlp and tries again on its own.
- **Android: the app could close by itself after cancelling or after errors.** Cancelling no longer runs on the screen's thread, and unexpected errors during a download are caught instead of closing the app.
- Android: the yt-dlp version showed "?" before the first update; it now shows "built-in".

### Added
- Android: if the app ever closes unexpectedly, the error details are shown on the next start, with a **Copy** button to send them in a bug report.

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
