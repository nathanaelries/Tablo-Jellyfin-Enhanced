# Tablo-Jellyfin-Enhanced

**AI disclosure** — OpenAI Codex wrote substantial portions of the Quick Sync wrapper, recovery code, tests and documentation. The results come from hardware tests and live playback observations.

An independent set of fixes for watching fourth-generation Tablo channels in Jellyfin. The original symptom was simple. A show played normally on a Roku, then a commercial started and the picture repeated, froze, or never came back.

**December 28 update** · [Hardware scaling results and automatic recovery tests](docs/hardware-scaling.md) · [Install or roll back](docs/quicksync.md)

We found failures at **three different layers**. A shared tuner could lose its place, a station could change its stream identifiers, or one viewer's Intel encoder could stop while another viewer kept watching. The components here can be installed separately.

| Symptom | Start here | Scope |
| --- | --- | --- |
| Guide loads but tuning fails after a router or tuner restart | [Automatic address recovery](docs/recovery.md) | All viewers using this bridge |
| Commercial repeats, long pause when the show returns, or two channels open the same feed | [Tablo2Plex bridge](docs/bridge.md) | All users of the configured tuner |
| One player drops out and the log shows Intel QSV error −15 or FFmpeg exit 234 | [Quick Sync wrapper](docs/quicksync.md) | Matching live HLS transcodes, across profiles |
| Live captions vanish on a Roku even with captions enabled | [Personal caption service](docs/captions.md) | One authenticated Jellyfin profile through the configured proxy |
| A tuner remains occupied after playback stops | [Idle stream guard](docs/guard.md) | Optional, starts in dry-run mode |

**Start with the [diagnostic guide and evidence](docs/diagnosis.md).** A five-second silent black screen was present in one incoming broadcast. Restarting the encoder would not recover those missing pictures.

## Build and test the bridge

Linux with rootless Podman is the reference environment. The build needs network access. The test suite uses synthetic inputs and local test servers. No Tablo sign-in or Jellyfin credentials are needed for these tests.

```sh
git clone https://github.com/nathanaelries/Tablo-Jellyfin-Enhanced.git
cd Tablo-Jellyfin-Enhanced
podman build -t localhost/tablo-jellyfin-enhanced:test .
# Python 3 with requests and Pillow is needed for the host tests.
./tests/run.sh
```

See [installation and rollback](docs/bridge.md) before connecting a real tuner. Back up the existing configuration and make changes when nobody is watching or recording.

## How the pieces fit

```mermaid
flowchart LR
    T[Tablo] --> B[Tablo2Plex with bridge fixes]
    B --> J[Jellyfin Live TV]
    J --> D[Direct playback]
    J --> Q[Optional Quick Sync wrapper]
    J --> C[Optional profile caption renderer]
    Q --> R[Regular clients]
    C --> P[Selected profile]
```

The caption renderer uses a separate playback path. It does not turn captions on for the household. The Quick Sync wrapper does not add subtitles. Both are optional and require compatible Intel hardware in the documented configuration.

## Project status

The fixes were developed with a fourth-generation Tablo, Linux, Jellyfin and Moonfin on Roku. ION Mystery was the main test case. Five channels returned audio and video in the wider bridge test. The full lineup was not individually tested. One regular Roku session crossed two live ad breaks without a measured stall or encoder restart. [Read the field results and remaining audio timing concerns](docs/live-validation.md).

This project does not supply TV channels, account credentials, recordings or guide data. Use your own authorized tuner. It is independent of Tablo, Jellyfin, Moonfin, Roku and Intel. See [upstream attribution and licensing](NOTICE.md) and [how to report a problem](docs/diagnosis.md#reporting-a-problem).
