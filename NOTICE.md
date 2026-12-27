# Attribution and licensing

The tuner integration builds on [Tablo2Plex by HearHellacopters](https://github.com/hearhellacopters/tablo2plex/tree/9e521a51c8d9a9a1305e950c2da5b51d5d7d623e). The build fetches the pinned 1.0.12 sources and applies local changes to the guide numbering, stream dispatch, request timeout and listener address.

The upstream [README](https://github.com/hearhellacopters/tablo2plex/blob/9e521a51c8d9a9a1305e950c2da5b51d5d7d623e/README.md#license) names MIT. Its [package metadata](https://github.com/hearhellacopters/tablo2plex/blob/9e521a51c8d9a9a1305e950c2da5b51d5d7d623e/package.json) names ISC. This repository records both declarations without choosing between them. Clarify terms with the upstream author before redistributing a combined build.

The container also uses Node.js, Alpine Linux, FFmpeg, the upstream project's dependencies and the [keypress fork](https://github.com/hearhellacopters/keypress). The Jellyfin wrapper uses the FFmpeg supplied by the user's Jellyfin installation. The caption service uses Python, Pillow, Requests and locally installed fonts. Their respective licenses apply. This repository does not include those binaries or fonts.

No separate license has been selected for original additions to this repository.
