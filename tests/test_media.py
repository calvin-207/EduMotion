import subprocess
from pathlib import Path


from edumotion import media


def fake_probe():
    return {
        "format": {"duration": "5.0"},
        "streams": [
            {"codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080,
             "avg_frame_rate": "30/1", "duration": "5.0"},
            {"codec_type": "audio", "codec_name": "aac", "duration": "5.0"},
        ],
    }


def test_inspect_video_checks_streams_resolution_fps_and_duration(monkeypatch, tmp_path):
    monkeypatch.setattr(media, "probe_media", lambda path, ffprobe_bin="ffprobe": fake_probe())
    report = media.inspect_video(tmp_path / "video.mp4", expected_duration=5.0)
    assert report["status"] == "needs_human_review"
    assert all(item["status"] == "passed" for item in report["checks"])
    assert report["video"]["has_audio"] is True


def test_inspect_video_fails_resolution_mismatch(monkeypatch, tmp_path):
    monkeypatch.setattr(media, "probe_media", lambda path, ffprobe_bin="ffprobe": fake_probe())
    report = media.inspect_video(tmp_path / "video.mp4", expected_width=1280)
    assert report["status"] == "failed"


def test_extract_cover_and_delivery_bundle(monkeypatch, tmp_path):
    def fake_run(args, timeout=120):
        Path(args[-1]).write_bytes(b"png")
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(media, "_run", fake_run)
    monkeypatch.setattr(media, "probe_media", lambda path, ffprobe_bin="ffprobe": fake_probe())
    video = tmp_path / "preview.mp4"
    subtitles = tmp_path / "subtitles.srt"
    video.write_bytes(b"mp4")
    subtitles.write_text("1\\n00:00:00,000 --> 00:00:01,000\\n你好\\n", encoding="utf-8")
    cover = media.extract_cover(video, tmp_path / "cover.png")
    result = media.copy_delivery_bundle(video, subtitles, cover, tmp_path / "output")
    assert set(result) == {"成片.mp4", "字幕.srt", "封面.png"}
    assert (tmp_path / "output" / "成片.mp4").read_bytes() == b"mp4"


def test_extract_cover_clamps_requested_time_for_short_video(monkeypatch, tmp_path):
    commands = []

    def fake_run(args, timeout=120):
        commands.append(args)
        Path(args[-1]).write_bytes(b"png")
        return subprocess.CompletedProcess(args, 0, "", "")

    short_probe = {
        "format": {"duration": "0.5"},
        "streams": [{"codec_type": "video", "avg_frame_rate": "30/1"}],
    }
    monkeypatch.setattr(media, "_run", fake_run)
    monkeypatch.setattr(media, "probe_media", lambda path, ffprobe_bin="ffprobe": short_probe)
    video = tmp_path / "short.mp4"
    video.write_bytes(b"mp4")
    cover = media.extract_cover(video, tmp_path / "cover.png", at_seconds=2.0)
    assert cover.is_file()
    seek_index = commands[0].index("-ss")
    assert float(commands[0][seek_index + 1]) < 0.5
