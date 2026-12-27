# Recovering from a changed Tablo address

A firmware update coincided with a DHCP address change. The bridge still listed 93 channels from its cache while Jellyfin received zero bytes on a new tune. Updating the saved address restored playback.

The enhanced image enables `TABLO_REDISCOVER=true`. Build and deploy it using the [bridge instructions](bridge.md). Set `-e TABLO_REDISCOVER=false` when creating the container to disable it. Use this feature only on a trusted LAN with a fourth-generation Tablo reporting an RFC 1918 IPv4 address on HTTP port 8887.

## What happens during recovery

1. The bridge checks the local server ID at startup, once per minute and before tuning. Concurrent checks share one result.
2. After three failed local probes, the bridge queries the Tablo account over HTTPS at most once per minute. Healthy checks need no cloud access.
3. It matches the configured server ID against both the account and the new local endpoint. Redirects and unsupported destinations are rejected. A server ID over local HTTP does not authenticate a hostile peer.
4. It verifies the updated encrypted data, writes the previous file to `creds.bin.previous` and atomically replaces `creds.bin`. Keep the output directory private and writable. A failed lookup or write leaves the old address in use.
5. The next watch uses the verified address. An empty watch response is retried once if the tuner moved during that request. No Jellyfin or bridge restart is required. Existing FFmpeg processes are left alone.

If the device is offline or the cloud still shows its old address, new tunes can fail until a later check succeeds. A player that closed its request may need to reopen the channel. Recovery cannot fill gaps in recordings during a tuner outage. For repeated failures, verify power, network access, account sign-in and directory permissions. Stop the bridge before restoring a backup and keep the original container hostname.

## Verification

Six [offline tests](../tests/test-recovery.js) cover normal operation, concurrent tunes, a move during a watch request, lookup throttling, rejected addresses or identities, and configuration edits. Run them with the [full suite](../README.md#build-and-test-the-bridge).

On December 26, 2026 an isolated container used a temporary credentials copy with a simulated unreachable address. The healthy check made zero account requests. Three failed probes led to one real account lookup. The tuner on the LAN confirmed its identity and both the updated copy and backup were verified. After deployment, Jellyfin opened ION Mystery with HTTP 200, H.264 video and AAC audio. We did not force a live DHCP change or interrupt an active recording.
