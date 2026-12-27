from stream_guard import *

source = "native_" + "a" * 32 + "_" + "b" * 32
lid = "c" * 32 + "_" + "d" * 32 + "_" + source
events = [
    'HdHomerunHost: GetChannelStream: channel id: "hdhr_504.3". stream id: "'
    + source
    + '"',
    'MediaSourceManager: Live stream opened: MediaSourceInfo { LiveStreamId: "'
    + lid
    + '" }',
]
o = {}
c = {}
w = {}
read_events(events, c, o)
assert o[source][:2] == (lid, "504.3")
now = datetime.now(timezone.utc)
for sessions, timers in [
    ([{"NowPlayingItem": {"Type": "TvChannel"}, "PlayState": {"IsPaused": True}}], []),
    ([{"PlayState": {"LiveStreamId": lid}}], []),
    ([], [dict(Status="InProgress", ExternalChannelId="hdhr_504.3")]),
    (
        [],
        [dict(Status="New", ExternalChannelId="hdhr_504.3", StartDate=now.isoformat())],
    ),
    ([], [dict(Status="InProgress")]),
]:
    assert not candidates(o, set(), w, 0)
    assert not candidates(o, protected(sessions, timers, now), w, 90)
    assert not w
assert not candidates(o, set(), w, 0)
assert not candidates(o, set(), w, 59)
assert candidates(o, set(), w, 60) == [o[source]]
read_events(['Live stream "' + source + '" consumer count is now 0'], c, o)
assert not o
print("guard tests passed")
