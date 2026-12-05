import edumotion.fonts as fonts


def test_ensure_marker_fonts_reuses_cached_woff2_files_without_network(monkeypatch, tmp_path):
    specs = {
        "cjk": {"filename": "CJK.ttf", "output_filename": "CJK.woff2", "url": "https://example.invalid/cjk.ttf", "minimum_bytes": 8},
        "latin_regular": {"filename": "Latin.ttf", "output_filename": "Latin.woff2", "url": "https://example.invalid/latin.ttf", "minimum_bytes": 8},
        "latin_bold": {"filename": "Latin-Bold.ttf", "output_filename": "Latin-Bold.woff2", "url": "https://example.invalid/latin-bold.ttf", "minimum_bytes": 8},
    }
    monkeypatch.setattr(fonts, "FONT_SPECS", specs)

    for spec in specs.values():
        (tmp_path / spec["filename"]).write_bytes(b"\x00\x01\x00\x00" + b"fontdata")
        (tmp_path / spec["output_filename"]).write_bytes(b"wOF2" + b"x" * 2048)

    def fail_network(*args, **kwargs):
        raise AssertionError("cached fonts should not trigger a network request")

    monkeypatch.setattr(fonts, "urlopen", fail_network)
    result = fonts.ensure_marker_fonts(tmp_path)
    assert set(result) == {"cjk", "latin_regular", "latin_bold"}
    assert all(path.suffix == ".woff2" and path.is_file() for path in result.values())


def test_ensure_marker_fonts_downloads_and_converts_ttf(monkeypatch, tmp_path):
    specs = {
        "cjk": {"filename": "CJK.ttf", "output_filename": "CJK.woff2", "url": "https://example.invalid/cjk.ttf", "minimum_bytes": 8},
        "latin_regular": {"filename": "Latin.ttf", "output_filename": "Latin.woff2", "url": "https://example.invalid/latin.ttf", "minimum_bytes": 8},
        "latin_bold": {"filename": "Latin-Bold.ttf", "output_filename": "Latin-Bold.woff2", "url": "https://example.invalid/latin-bold.ttf", "minimum_bytes": 8},
    }
    monkeypatch.setattr(fonts, "FONT_SPECS", specs)

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b"\x00\x01\x00\x00" + b"fontdata"

    monkeypatch.setattr(fonts, "urlopen", lambda request, timeout: Response())
    monkeypatch.setattr(fonts, "_convert_to_woff2", lambda source, target: target.write_bytes(b"wOF2" + b"x" * 2048))
    result = fonts.ensure_marker_fonts(tmp_path)
    assert all(path.read_bytes().startswith(b"wOF2") for path in result.values())
