"""Opt-in real Chromium test. Each case uses its own temporary local database."""

import os
import socket
from contextlib import contextmanager
from threading import Thread
from time import monotonic, sleep

import pytest
import uvicorn

from mathcoach.api import create_app

pytestmark = pytest.mark.skipif(
    not os.getenv("MATHCOACH_E2E"), reason="请配置浏览器以运行端到端测试"
)


@contextmanager
def serve(app):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        srv = uvicorn.Server(uvicorn.Config(app, log_level="error", ws="none"))
        thread = Thread(target=srv.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            end = monotonic() + 8
            while not srv.started and monotonic() < end:
                sleep(0.05)
            assert srv.started
            yield f"http://127.0.0.1:{port}"
        finally:
            srv.should_exit = True
            thread.join(5)


@pytest.mark.parametrize("width", [1360, 390])
def test_teacher_student_flow(tmp_path, monkeypatch, width):
    from playwright.sync_api import expect, sync_playwright

    monkeypatch.delenv("MATHCOACH_API_KEY", raising=False)
    app = create_app(tmp_path / "browser.db", taxonomy_path="")
    with serve(app) as url, sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        try:
            p = b.new_page(viewport={"width": width, "height": 860})
            p.set_default_timeout(4500)
            errors = []
            p.on("pageerror", lambda e: errors.append(str(e)))
            p.goto(url)
            expect(p.locator("#heroAction")).to_have_text("用示例学生体验")
            p.locator("#heroAction").click()
            expect(p.locator("#diagnosisForm textarea").first).to_have_value(
                "已知 f(x)=x³−3x，在区间 [0, 2] 上求最小值。"
            )
            p.locator("#diagnosisForm button[type=submit]").click()
            expect(p.locator("#diagnosisResult")).to_contain_text("最小值为 −2")
            p.locator("#diagnosisResult").get_by_text(
                "闭区间极值与最值", exact=True
            ).click()
            for answer, next_title in [
                ("0", "导数符号与单调性"),
                ("-1", "闭区间极值与最值"),
                ("-16", None),
            ]:
                p.locator("[name=probeAnswer]").fill(answer)
                p.locator("#probe button[type=submit]").click()
                if next_title:
                    p.locator("#probe").get_by_text("继续验证 · " + next_title).click()
            p.locator("#probe").get_by_text("进入专题训练").click()
            p.locator("#task").get_by_text("获取提示").click()
            expect(p.locator("#task")).to_contain_text("提示 1")
            p.locator("#task [name=answer]").fill("4")
            p.locator("#task [name=checkpoint]").fill("-3")
            p.locator("#task button[type=submit]").click()
            expect(p.locator("#feedback")).to_contain_text("辅助完成")
            p.locator("#feedback").get_by_text("继续训练").click()
            expect(p.locator("#task")).to_contain_text("诊断")
            p.locator("#task [name=answer]").fill("6")
            p.locator("#task [name=checkpoint]").fill("-5")
            p.locator("#task button[type=submit]").click()
            expect(p.locator("#feedback")).to_contain_text("无提示短答通过")
            p.reload()
            expect(p.locator("#passCount")).to_have_text("1")
            p.locator("#newStudent").click()
            p.locator("#studentForm [name=name]").fill("同学乙")
            p.locator("#studentForm button[type=submit]").click()
            expect(p.locator("#passCount")).to_have_text("0")
            for page in ("overview", "map", "diagnosis", "training", "teacher"):
                p.locator(f'[data-page="{page}"]').click()
                assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            assert not errors and p.locator("#message").inner_text() == ""
        finally:
            b.close()


@pytest.mark.skipif(not os.getenv("TAXONOMY_CHECKOUT"), reason="可选真实图谱浏览器测试")
def test_teacher_extension_browser(tmp_path, monkeypatch):
    """Verify the external data review gate and one hard-edge backtrack."""
    import json
    from pathlib import Path

    from playwright.sync_api import expect, sync_playwright

    from mathcoach.taxonomy import snapshot

    monkeypatch.delenv("MATHCOACH_API_KEY", raising=False)
    path = tmp_path / "snapshot.json"
    path.write_text(
        json.dumps(snapshot(Path(os.environ["TAXONOMY_CHECKOUT"]))), encoding="utf-8"
    )
    app = create_app(tmp_path / "browser.db", taxonomy_path=path)
    app.state.store.create_student("示例", "高二", "")
    with serve(app) as url, sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        try:
            p = b.new_page()
            p.set_default_timeout(6000)
            p.goto(url)
            p.locator("[data-page=map]").click()
            expect(p.locator("#mapMeta")).to_contain_text("909")
            p.locator("#topicSearch").fill("cnm_h227")
            p.locator("[data-topic=cnm_h227]").click()
            expect(p.locator("#topicDetail")).to_contain_text("极值的条件")
            p.locator("#topicDetail").get_by_text("开始知识点诊断").click()
            p.locator("#probe").get_by_text("审核本节点题目").click()
            form = p.locator("#reviewList form").first
            form.locator("[name=answer]").fill("3")
            form.locator("[type=checkbox]").check()
            form.locator("[type=submit]").click()
            expect(p.locator("#reviewList")).to_contain_text("已审核")
            p.locator("#reviewList").get_by_text("返回知识图谱").click()
            p.locator("#topicDetail").get_by_text("开始知识点诊断").click()
            p.locator("[name=probeAnswer]").fill("0")
            p.locator("#probe button[type=submit]").click()
            expect(p.locator("#probe")).to_contain_text("继续验证 · 极值的条件")
            p.reload()
            expect(p.locator("#heroTitle")).to_contain_text("极值的条件")
        finally:
            b.close()
