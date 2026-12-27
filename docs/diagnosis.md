# Diagnosing a live TV interruption

Start with one channel, two clients and a clock. Record the approximate time of the transition, whether the player paused, jumped backward or closed, and whether the second client was affected. A client can play out its buffer after an encoder has already stopped. Server counters cannot prove what appeared on the screen.

| Evidence | Likely cause | Next check |
| --- | --- | --- |
| Both viewers stall and the tuner logs retries | Delayed segment or stale playlist | Check segment timestamps and whether the next response overlaps the previous one. |
| Sound and picture disappear just as the show returns | Programme map changed | Compare the audio and video packet identifiers on each side. Test the [bridge](bridge.md). |
| Only one viewer drops, with Quick Sync error −15 and exit 234 | A transcode could not adapt to new frame properties | Check resolution, pixel format and hardware context changes. Test [Quick Sync](quicksync.md). |
| The picture leads speech after joining mid-show | Different start times for the first decoded frame and audio | Compare content with the input. Packet timestamps alone can appear correct. |
| Live TV lacks captions, but movies work | The station may carry embedded text that is lost when transcoded | Verify the input carries captions during dialogue. Try [personal captions](captions.md). |
| A note appears as a square | Missing glyph in the primary font | Check the symbol font with ♪ and ♫. |
| A different network appears under a familiar channel number | Duplicate numbering, wrong mapping or inserted material | Compare lineup IDs, guide IDs and tuner requests. An ad for a different network is not proof the tuner switched. |
| A stream appears stuck after leaving playback | An abandoned tuner session may still be open | Review active and paused users and timers before testing the [guard](guard.md). |

## What we reproduced

These observations come from one installation and are not universal performance guarantees.

- **Shared tuner versus individual playback.** Two Moonfin Roku clients shared one ION Mystery feed. The regular Quick Sync transcode exited during resolution changes while the separately rendered caption stream kept advancing.
- **Returning from ads.** A station changed its video and audio packet identifiers from 256 and 257 to 481 and 492. The original reader stopped delivering the selected tracks about 41 seconds into an 83-second replay. Stable identifiers carried the full replay through the caption path. The longest measured video frame interval was about 33 ms. [The synthetic regression](../tests/test-pids.js) reproduces the identifier change without broadcast content.
- **Timing.** A synthetic 360p → 1080p → 360p test originally stopped at 12 seconds. After the renderer change it delivered 30 seconds of video and audio. The midstream lip-sync correction was separately verified on a Roku.
- **Recovery.** Two forced worker failures in isolated tests recovered on the same playlist before and after playlist rollover. A separate test confirmed that a memory failure in one worker group left another group running.
- **Source limitations.** Approximately five seconds of silence and black video appeared in both the inbound and delivered video during one commercial. The content was already blank at the server.
- **Wider deployment.** The original lineup contained 93 internet channels. Welcome Home, At the Movies, AccuWeather, Science Is Amazing and ION Mystery returned audio and video in representative testing. One initial tune required a retry. This does not establish compatibility with every station.
- **Regular Quick Sync.** The original command stopped after 53 frames in one synthetic run. Both revised encoders completed the transition test. An isolated replay of the affected client's source crossed 15 size changes and produced 3,309 frames. At publication the production-wide restarts were queued for idle time. A commercial break with both playback paths updated had not yet been verified.

## Test map

Run `./tests/run.sh` after building the container. It covers timed retries, fallback, duplicate numbering, stream identifier changes, standard reader recovery, guard policy, account selection and encoder scope. It needs no production server. The two optional hardware tests in [captions](captions.md) and [Quick Sync](quicksync.md) require a compatible GPU and host FFmpeg.

For an end-to-end check, watch the same channel from two accounts. Check the last minute before a break, ads of different lengths, the return to the programme, sound, caption timing and the next channel change. Verify the guide and a test recording afterwards.

## Reporting a problem

Open a [repository issue](https://github.com/nathanaelries/Tablo-Jellyfin-Enhanced/issues) with the component, software versions, tuner generation, GPU, client, direct-play or transcode status, approximate timing, reproduction steps and a short sanitized error excerpt. State whether the stock upstream version behaves the same way.

Do not upload full logs, credentials, real stream URLs, device identifiers, private domains, account names, programme recordings or unredacted screenshots. Prefer a synthetic test. For upstream reports, isolate the relevant component and check existing [Tablo2Plex issues](https://github.com/hearhellacopters/tablo2plex/issues) or [Jellyfin reporting guidance](https://jellyfin.org/docs/general/contributing/issues/).
