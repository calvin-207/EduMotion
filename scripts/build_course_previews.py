"""Build offline previews and an index from checked-in candidate lesson assets."""
import argparse
import json
import re
from pathlib import Path
from html import escape

from edumotion.composition import build_storyboard_preview

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def build_all(root: Path, output: Path):
    series = load(root / "curriculum/grade4/course_index.json")
    output.mkdir(parents=True, exist_ok=True)
    links = []
    previous_module = None
    for lesson in series["lessons"]:
        module = lesson.get("module", "大数的认识")
        if module != previous_module:
            links.append(f'<li class="module"><h2>{escape(module)}</h2></li>')
            previous_module = module
        folder = root / lesson["path"]
        task = load(folder / "01_任务.json")
        style_id = task.get("style_id", "math-lab-v1")
        if not isinstance(style_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,48}", style_id):
            raise ValueError(f"lesson {lesson['id']} has an invalid style_id: {style_id!r}")
        tokens_path = root / "styles" / style_id / "tokens.json"
        if not tokens_path.is_file():
            raise ValueError(f"lesson {lesson['id']} references missing style tokens: {style_id}")
        tokens = load(tokens_path)
        if tokens.get("style_id") != style_id:
            raise ValueError(f"lesson {lesson['id']} style token id does not match task style_id: {style_id}")
        sb = load(folder / "07_分镜.json")
        sb["title"] = lesson["title"]
        quiz = load(folder / "练习.json")["questions"]
        filename = lesson["id"] + ".html"
        build_storyboard_preview(sb, output / filename, tokens, exercises=quiz)
        links.append(f'<li><a href="{filename}">{escape(lesson["title"])}</a><small>{len(sb["scenes"])}幕 · {len(quiz)}题</small></li>')
    (output / "index.html").write_text(
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>EduMotion 数学探索</title><style>body{font:18px/1.6 system-ui,sans-serif;background:#f5f7ff;color:#17233b;max-width:760px;margin:32px auto;padding:0 18px}li{list-style:none;margin:12px 0;padding:18px;background:white;border-radius:12px}ul{padding:0}a{color:#245bc2;font-weight:700}small{display:block;color:#65728c}.module{background:transparent;padding:4px 0;margin-top:28px}.module h2{font-size:23px;margin:0}</style>'
        '<h1>四年级数学探索 · 41节微课</h1><p>离线学习预览，无配音。候审教学内容，非正式教材同步课。选择任意课题开始探索。</p><ul>'
        + "".join(links) + '</ul></html>', encoding="utf-8")
    return len(links)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "build/learning-previews")
    args = parser.parse_args()
    print(f"Built {build_all(ROOT, args.output)} lesson previews at {args.output}")
