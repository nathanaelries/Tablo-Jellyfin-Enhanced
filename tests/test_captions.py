import os, sys, tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path("captions").resolve()))
with tempfile.TemporaryDirectory() as work:
    os.environ.update(CAPTION_USER_ID="1" * 32, RUNTIME_DIRECTORY=work)
    import automatic as cc
    from relay import MUSIC

    assert MUSIC.search("♪ music ♫")
    with patch.object(cc, "Job") as job:
        for source in [
            {},
            dict(IsInfiniteStream=False),
            dict(
                IsInfiniteStream=True,
                LiveStreamId="fake",
                Id="native_test",
                Path="/Videos/file",
            ),
        ]:
            assert not cc.prepare(dict(MediaSources=[source]), {})
        job.assert_not_called()
    with patch.object(cc.requests, "get") as get:
        handler = object.__new__(cc.Handler)
        handler.headers = {"Authorization": "synthetic"}
        handler.reply = lambda status: status
        handler.path = (
            "/Items/"
            + "2" * 32
            + "/PlaybackInfo?AutoOpenLiveStream=true&UserId="
            + "3" * 32
        )
        assert handler.do_POST() == 418
        get.assert_not_called()
        handler.path = handler.path.replace("3" * 32, "1" * 32)
        get.return_value.status_code = 200
        get.return_value.json.return_value = {"Id": "4" * 32}
        assert handler.do_POST() == 418
        get.assert_called_once()
print("PASS caption account checks and playback exclusions")
