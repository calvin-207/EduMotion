import hashlib
import json
from pathlib import Path

from edumotion.composition import HyperFramesCompositionBuilder
from edumotion.media import copy_delivery_bundle
from edumotion.pipeline import Pipeline
from edumotion.timeline import build_timeline, normalize_alignment, write_timeline

ROOT = Path(__file__).resolve().parents[1]


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def finish(pipeline: Pipeline, project: Path, stage: str, artifacts: dict[str, str]) -> None:
    pipeline.start(project, stage)
    for relative, content in artifacts.items():
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    pipeline.complete(project, stage)


def test_mocked_end_to_end_production_workflow(tmp_path):
    pipeline = Pipeline(ROOT / "config/pipeline.yaml")
    project = tmp_path / "MATH-G4-E2E"
    task = json.loads((ROOT / "examples/MATH-G4-001/01_任务.json").read_text(encoding="utf-8"))
    storyboard = json.loads((ROOT / "examples/MATH-G4-001/07_分镜.json").read_text(encoding="utf-8"))
    storyboard["project_id"] = project.name

    finish(pipeline, project, "task", {"01_任务.json": json.dumps(task, ensure_ascii=False)})
    finish(pipeline, project, "research", {"02_资源.md": "已核验的测试研究资料"})
    finish(pipeline, project, "questions", {"03_疑问.md": "无未解决P0"})
    finish(pipeline, project, "script", {"04_初稿.md": "测试初稿"})
    finish(
        pipeline,
        project,
        "review",
        {
            "05_改稿.html": "<html><body>review</body></html>",
            "05_审核意见.json": json.dumps({"approved": True, "blocking": "", "suggestions": ""}),
        },
    )
    pipeline.approve(project, "review")
    finish(pipeline, project, "final_script", {"06_定稿.md": "已批准的测试定稿"})
    pipeline.approve(project, "final_script")
    finish(
        pipeline,
        project,
        "storyboard",
        {
            "07_分镜.json": json.dumps(storyboard, ensure_ascii=False),
            "07_分镜预览.html": "<html><body>mock storyboard preview</body></html>",
            "07_分镜审核.json": json.dumps({"approved": True, "blocking": "", "suggestions": ""}),
        },
    )
    pipeline.approve(project, "storyboard")

    spoken_text = "\n".join(scene["narration"]["spoken_text"] for scene in storyboard["scenes"])
    characters = list(spoken_text)
    starts = [index * 0.04 for index in range(len(characters))]
    ends = [value + 0.03 for value in starts]
    audio_duration = max(ends) + 1.0
    audio_bytes = b"mock-mp3-audio"
    raw_alignment = {
        "schema_version": 1,
        "provider": "elevenlabs",
        "voice_id": "mock-voice",
        "model_id": "mock-model",
        "text": spoken_text,
        "audio_sha256": hashlib.sha256(audio_bytes).hexdigest(),
        "audio_duration_seconds": audio_duration,
        "alignment": {
            "characters": characters,
            "character_start_times_seconds": starts,
            "character_end_times_seconds": ends,
        },
    }
    pipeline.start(project, "voice")
    (project / "08_旁白.mp3").write_bytes(audio_bytes)
    write_json(project / "08_旁白原始对齐.json", raw_alignment)
    pipeline.complete(project, "voice")

    pipeline.start(project, "alignment")
    normalize_alignment(project / "08_旁白原始对齐.json", project / "08_旁白对齐.json", audio_duration)
    pipeline.complete(project, "alignment")

    pipeline.start(project, "timeline")
    alignment = json.loads((project / "08_旁白对齐.json").read_text(encoding="utf-8"))
    timeline, srt = build_timeline(storyboard, alignment)
    write_timeline(timeline, srt, project / "09_时间轴.json", project / "09_字幕.srt")
    pipeline.complete(project, "timeline")

    pipeline.start(project, "animation")
    tokens = json.loads((ROOT / "styles/math-lab-v1/tokens.json").read_text(encoding="utf-8"))
    HyperFramesCompositionBuilder().build(
        project / "10_hyperframes",
        storyboard,
        timeline,
        project / "08_旁白.mp3",
        style_tokens=tokens,
        resolution=task["resolution"],
    )
    pipeline.complete(project, "animation")
    pipeline.approve(project, "animation")

    finish(pipeline, project, "render", {"11_预览.mp4": "mock-mp4"})
    pipeline.start(project, "inspection")
    quality = {
        "schema_version": 1,
        "status": "needs_human_review",
        "checks": [{"name": "mocked_media_probe", "status": "passed", "details": "mock fixture"}],
        "video": {
            "duration_seconds": timeline["total_duration_seconds"],
            "width": 1920,
            "height": 1080,
            "fps": 30,
            "has_audio": True,
            "has_video": True,
        },
        "notes": ["这是模拟测试，不是真实媒体验收。"],
    }
    write_json(project / "11_质检.json", quality)
    pipeline.complete(project, "inspection")

    pipeline.start(project, "delivery")
    (project / "11_封面.png").write_bytes(b"mock-png")
    copy_delivery_bundle(
        project / "11_预览.mp4",
        project / "09_字幕.srt",
        project / "11_封面.png",
        project / "output",
    )
    pipeline.complete(project, "delivery")
    pipeline.approve(project, "delivery")

    states = pipeline.status(project)
    assert states["review"] == "approved"
    assert states["final_script"] == "approved"
    assert states["storyboard"] == "approved"
    assert states["animation"] == "approved"
    assert states["delivery"] == "approved"
    assert all(states[name] == "completed" for name in ("voice", "alignment", "timeline", "render", "inspection"))
    assert (project / "output/成片.mp4").read_text(encoding="utf-8") == "mock-mp4"
