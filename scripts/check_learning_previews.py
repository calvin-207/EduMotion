"""Real Chromium checks for all learner previews at desktop and phone sizes."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PREVIEWS = ROOT / "build/learning-previews"
SHOTS = ROOT / "build/learning-screenshots"


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    count = 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width, height in [(1440, 900), (390, 844)]:
            page = browser.new_page(viewport={"width": width, "height": height})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            for path in sorted(PREVIEWS.glob("G4-*.html")):
                page.goto(path.as_uri())
                lesson = next(item for item in course_index["lessons"] if item["id"] == path.stem)
                task = json.loads((ROOT / lesson["path"] / "01_任务.json").read_text(encoding="utf-8"))
                expected_style = task.get("style_id", "math-lab-v1")
                assert page.locator("body").get_attribute("data-style-id") == expected_style, (path.name, expected_style)
                assert page.locator(".scene-card:visible").count() == 1
                assert page.locator("#prev").is_disabled()
                total = page.locator(".scene-card").count()
                for step in range(total):
                    assert page.locator(".scene-card:visible").count() == 1
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), (path.name, width, step)
                    if step in {0, 1, total-1}:
                        page.screenshot(path=str(SHOTS / f"{path.stem}-{width}-{step+1}.png"), full_page=True)
                    page.locator("#next").click()
                assert page.locator(".practice").is_visible()
                assert page.locator("#next").is_disabled()
                for question in page.locator(".practice fieldset").all():
                    question.locator('[data-correct="false"]').first.click()
                    assert "再想一想" in question.locator(".feedback").inner_text()
                    question.locator('[data-correct="true"]').click()
                    assert "答对了" in question.locator(".feedback").inner_text()
                assert "3 / 3" in page.locator("#score").inner_text()
                page.screenshot(path=str(SHOTS / f"{path.stem}-{width}-practice.png"), full_page=True)
                page.locator("#prev").click()
                assert page.locator(".scene-card:visible").count() == 1
                assert not errors, errors
                count += 1
            page.close()
        browser.close()
    course_index = json.loads((ROOT / "curriculum/grade4/course_index.json").read_text(encoding="utf-8"))
    expected = len(course_index["lessons"]) * 2
    assert count == expected, (count, expected)
    print(f"Chromium smoke test passed: {count} lesson/viewport combinations")


if __name__ == "__main__":
    main()
