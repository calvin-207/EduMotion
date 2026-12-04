from edumotion import diagnostics


def test_environment_report_marks_ready_when_system_dependencies_are_present(monkeypatch, tmp_path):
    monkeypatch.setattr(diagnostics, "_version", lambda binary, args: "v22.19.0" if binary == "node" else "10.0.0")
    monkeypatch.setattr(diagnostics.shutil, "which", lambda binary: f"/usr/bin/{binary}")
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-key")
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", "test-voice")
    font = tmp_path / "font.ttf"
    font.write_bytes(b"font")
    monkeypatch.setenv("EDUMOTION_CJK_FONT", str(font))
    report = diagnostics.environment_report()
    assert report["ready"] is True
    assert report["blocking_count"] == 0
    assert report["warning_count"] == 0


def test_environment_report_blocks_missing_node_and_ffmpeg(monkeypatch):
    monkeypatch.setattr(diagnostics, "_version", lambda binary, args: None)
    monkeypatch.setattr(diagnostics.shutil, "which", lambda binary: None)
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.delenv("ELEVENLABS_VOICE_ID", raising=False)
    report = diagnostics.environment_report()
    assert report["ready"] is False
    assert report["blocking_count"] >= 4
    assert report["warning_count"] >= 1
