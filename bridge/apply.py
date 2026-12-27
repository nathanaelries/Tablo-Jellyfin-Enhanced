from recovery import integrate
from pathlib import Path

s = Path("src/Device.js").read_text()
s = s.replace(
    "async function parseGuideData(lineUp) {",
    """function guideNumber(channel, lineup) {
    const num = x => x[x.kind].major + "." + x[x.kind].minor;
    const base = num(channel);
    const matches = lineup.filter(x => num(x) === base)
        .sort((a,b) => a.identifier.localeCompare(b.identifier));
    const index = matches.indexOf(channel);
    if (index <= 0) return base;
    return channel[channel.kind].major + "." + (Number(channel[channel.kind].minor) + index * 100);
}

async function parseGuideData(lineUp) {""",
)
for kind in ["ota", "ott"]:
    old = "`" + "${el." + kind + ".major}${el." + kind + ".minor}1`"
    assert s.count(old) == 2
    s = s.replace(old, "guideNumber(el, lineUp)", 1).replace(
        old, "guideNumber(el, lineupParse)", 1
    )
s = s.replace("module.exports = {", "module.exports = {\n    parseGuideData,")


start = s.index("    if (CURRENT_STREAMS < TUNER_COUNT)")
end = s.index("    Logger.info(", s.index("function startUpMessage", start))
# Keep antenna admission independent of the four Jellyfin software slots.
prefix = """    if (selectedChannel.type === 'ott') {
        return require('./timed-feed').route(res, async () => {
            const reply = await reqTabloDevice('POST', CREDS_DATA.device.url,
                '/guide/channels/' + channelId + '/watch', CREDS_DATA.UUID, 'lh')
            return JSON.parse(reply.toString()).playlist_url
        }, spawn, message => Logger.info(channelId + ' ' + message))
    }
"""
s = s[:start] + prefix + s[start:]
s = s.replace(
    "method: method,\n                headers: headers,",
    "method: method,\n                signal: AbortSignal.timeout(10000),\n                headers: headers,",
    1,
)
assert "signal: AbortSignal.timeout" in s
Path("src/Device.js").write_text(integrate(s))

server = Path("src/Transmissions.js")
text = server.read_text()
assert "app.listen(CONST.PORT, ()" in text
server.write_text(
    text.replace("app.listen(CONST.PORT, ()", "app.listen(CONST.PORT, '127.0.0.1', ()")
)
