"use strict";
const $ = (id) => document.getElementById(id);
const stageNames = {
  diagnostic: "诊断",
  repair: "修复",
  independent: "独立应用",
  connection: "知识连接",
  transfer: "迁移",
  review: "延迟复测",
};
const statuses = {
  active: "进行中",
  waiting: "待复测",
  complete: "两次复测通过",
  paused: "待教师处理",
};
const resultNames = {
  independent_pass: "无提示短答通过",
  assisted_pass: "辅助完成",
  retry: "需要修复",
};
let students = [],
  catalog = [],
  profile = null;
function el(tag, value, cls) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  if (cls) node.className = cls;
  return node;
}
function button(label, fn, cls = "") {
  const b = el("button", label, cls);
  b.type = "button";
  b.addEventListener("click", () => run(fn, b));
  return b;
}
function clear(node) {
  node.replaceChildren();
}
function say(s = "") {
  $("message").textContent = s;
}
async function api(path, body) {
  const res = await fetch(
    "/api" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  const result = await res.json();
  if (!res.ok)
    throw new Error(
      typeof result.detail === "string"
        ? result.detail
        : JSON.stringify(result.detail),
    );
  return result;
}
async function run(fn, b) {
  say();
  if (b) b.disabled = true;
  try {
    await fn();
  } catch (e) {
    say(e.message || String(e));
  } finally {
    if (b) b.disabled = false;
  }
}
function sid() {
  const v = $("studentSelect").value;
  if (!v) throw new Error("请先新增或选择学生。");
  return v;
}
function openPage(id) {
  if (id === "teacher") run(loadDrafts);
  document
    .querySelectorAll(".page")
    .forEach((x) => x.classList.toggle("hidden", x.id !== id));
  document
    .querySelectorAll("nav button")
    .forEach((x) => x.classList.toggle("active", x.dataset.page === id));
  $("pageTitle").textContent = {
    overview: "学习总览",
    map: "知识图谱",
    diagnosis: "错题诊断",
    training: "个性化训练",
    teacher: "教研工作台",
  }[id];
}
function empty(parent, msg) {
  parent.append(el("div", msg, "empty"));
}
function tile(title, desc) {
  const d = el("div", undefined, "tile");
  d.append(el("h3", title), el("p", desc, "muted"));
  return d;
}
function panel(title) {
  const d = el("div", undefined, "panel");
  d.append(el("h2", title));
  return d;
}
function line(parent, label, value) {
  const d = el("p", undefined, "report-text");
  d.append(el("strong", label + "："), document.createTextNode(value ?? ""));
  parent.append(d);
}
function drawCatalog() {
  clear($("catalog"));
  for (const x of catalog) {
    const d = tile(x.name, x.module);
    line(d, "知识节点", x.nodes.join(" · "));
    line(d, "知识连接", x.connections.join("；"));
    line(d, "解题路径", x.path);
    d.append(
      button(
        "选择此目标",
        async () => {
          await api("/students/" + sid() + "/plans", { target: x.id });
          await refresh();
          openPage("training");
        },
        "secondary",
      ),
    );
    $("catalog").append(d);
  }
}
function renderPlans() {
  const plans = profile?.plans || [];
  $("activeCount").textContent = plans.length;
  $("passCount").textContent = plans.reduce(
    (n, p) => n + p.summary.independent,
    0,
  );
  $("reviewCount").textContent = plans.filter(
    (p) => p.status === "waiting",
  ).length;
  for (const id of ["plans", "trainingPlans"]) {
    const host = $(id);
    clear(host);
    if (!plans.length)
      empty(host, "暂无训练目标。可从知识地图或错题诊断中添加。");
    for (const p of plans) {
      const d = el("div", undefined, "tile");
      const row = el("div", undefined, "plan-row");
      const left = el("div");
      left.append(
        el("h3", p.name),
        el("span", statuses[p.status] || p.status, "tag"),
        el("small", p.reason),
      );
      row.append(
        left,
        button(
          p.status === "waiting" ? "检查复测" : "进入训练",
          async () => {
            openPage("training");
            await nextTask(p.id);
          },
          "secondary",
        ),
      );
      d.append(row);
      const steps = el("div", undefined, "steps");
      for (const [key, name] of Object.entries(stageNames))
        steps.append(el("span", name, p.stage === key ? "current" : ""));
      d.append(
        steps,
        el(
          "small",
          "作答 " +
            p.summary.attempts +
            " 次 · 无提示通过 " +
            p.summary.independent +
            " 次 · 依赖提示 " +
            p.summary.assisted +
            " 次",
        ),
      );
      if (p.due_at)
        d.append(
          el("p", "复测日期：" + new Date(p.due_at).toLocaleString(), "muted"),
        );
      if (p.history.length) {
        const details = el("details");
        details.append(el("summary", "查看训练记录"));
        for (const h of p.history.slice().reverse()) {
          const entry = tile(
            stageNames[h.stage] + " · " + resultNames[h.result],
            h.stem,
          );
          line(entry, "回答与关键量", h.answer + " / " + h.checkpoint);
          line(entry, "最高提示级别", h.hint_level);
          if (h.reasoning) line(entry, "学生思路", h.reasoning);
          line(entry, "训练安排", h.decision.reason);
          entry.append(
            button(
              "用此题复盘",
              () => {
                const f = $("diagnosisForm");
                f.elements.problem.value = h.stem;
                f.elements.attempt.value =
                  "答案 " +
                  h.answer +
                  "，关键量 " +
                  h.checkpoint +
                  "。" +
                  h.reasoning;
                clear($("diagnosisResult"));
                openPage("diagnosis");
              },
              "secondary",
            ),
          );
          details.append(entry);
        }
        d.append(details);
      }
      host.append(d);
    }
  }
}
async function refresh() {
  profile = $("studentSelect").value ? await api("/students/" + sid()) : null;
  renderPlans();
  renderHome();
  clear($("diagnosisHistory"));
  if (profile) {
    const records = await api("/students/" + sid() + "/diagnoses");
    if (!records.length) empty($("diagnosisHistory"), "暂无错题诊断");
    for (const record of records) {
      const b = button(
        record.problem.slice(0, 65) + (record.problem.length > 65 ? "…" : ""),
        () => {
          const f = $("diagnosisForm");
          f.elements.problem.value = record.problem;
          f.elements.attempt.value = record.attempt;
          showDiagnosis({ ...record.report, id: record.id });
          reveal("diagnosisResult");
        },
        "secondary",
      );
      $("diagnosisHistory").append(
        b,
        el("p", new Date(record.created_at).toLocaleString(), "muted"),
      );
    }
  }
}
async function init() {
  const health = await api("/health");
  $("modelStatus").textContent = health.model_enabled
    ? "模型已配置 · 连接待验证"
    : "离线训练模式";
  catalog = await api("/knowledge");
  for (const id of ["targetSelect", "draftTarget"]) {
    for (const x of catalog) {
      const o = el("option", x.name);
      o.value = x.id;
      $(id).append(o);
    }
  }
  drawCatalog();
  await loadStudents();
  await initGraph();
}
async function loadStudents(selected) {
  students = await api("/students");
  clear($("studentSelect"));
  if (!students.length) {
    const o = el("option", "请新建学生");
    o.value = "";
    $("studentSelect").append(o);
  }
  for (const s of students) {
    const o = el("option", s.name + " · " + s.grade);
    o.value = s.id;
    $("studentSelect").append(o);
  }
  if (selected) $("studentSelect").value = selected;
  await refresh();
}
function showDiagnosis(d) {
  clear($("diagnosisResult"));
  const box = panel(
    d.mode === "worked_example"
      ? "示例题 · 本地教研解析"
      : d.mode === "offline"
        ? "候选诊断（需验证）"
        : "模型教研报告（待教师核验）",
  );
  line(box, "首个错误", d.first_error);
  line(box, "解法", d.solution);
  line(box, "教学建议", d.teaching);
  for (const x of d.findings) {
    const sub = tile(
      x.kind +
        (x.target_id
          ? " · " + catalog.find((t) => t.id === x.target_id).name
          : ""),
      x.confidence === "observed" ? "可观察事实（根因需验证）" : "待验证假设",
    );
    line(sub, "表现", x.observation);
    if (x.evidence) line(sub, "原始证据", x.evidence);
    line(sub, "待修复能力", x.gap);
    line(sub, "修复建议", x.repair);
    if (x.target_id)
      sub.append(
        button("确认并创建训练", async () => {
          await api("/students/" + sid() + "/plans", {
            target: x.target_id,
            diagnosis_id: d.id,
          });
          await refresh();
          openPage("training");
        }),
      );
    box.append(sub);
  }
  if (d.probes?.length) {
    box.append(el("h3", "可以先验证哪些知识点？"));
    for (const point of d.probes) {
      const item = el("div");
      item.append(button(point.name, () => startProbe(point.id), "secondary"));
      if (point.hard?.length)
        item.append(
          el("small", "前置验证 · " + point.hard.map((x) => x.name).join("、")),
        );
      box.append(item);
    }
  }
  for (const r of d.recommendations || []) box.append(el("p", "• " + r));
  $("diagnosisResult").append(box);
}
async function nextTask(pid) {
  clear($("task"));
  clear($("feedback"));
  $("task").classList.remove("hidden");
  const student = sid();
  const data = await api("/plans/" + pid + "/next", {});
  if (student !== $("studentSelect").value) return;
  if (!data.problem) {
    $("task").append(
      el("h2", statuses[data.status] || data.status),
      el("p", data.reason || ""),
    );
    if (data.due_at)
      $("task").append(
        el("p", "复测时间：" + new Date(data.due_at).toLocaleString()),
      );
    await refresh();
    return;
  }
  const p = data.problem;
  $("task").append(
    el("span", stageNames[p.stage], "tag"),
    el("span", p.source, "tag"),
    el("p", p.stem, "task-title"),
  );
  const form = el("form");
  for (const [name, label] of [
    ["answer", p.answer_label],
    ["checkpoint", p.check_label],
    ["reasoning", "解题过程（可选；留给教师复核）"],
  ]) {
    const l = el("label", label);
    const inp = el(name === "reasoning" ? "textarea" : "input");
    inp.name = name;
    inp.required = name !== "reasoning";
    l.append(inp);
    form.append(l);
  }
  const hintBox = el("div");
  function drawHints(hints) {
    clear(hintBox);
    hints.forEach((h, i) =>
      hintBox.append(el("p", "提示 " + (i + 1) + "：" + h, "notice")),
    );
  }
  drawHints(data.hints);
  form.append(hintBox);
  const actions = el("div", undefined, "actions");
  const submit = el("button", "提交答案");
  submit.type = "submit";
  actions.append(
    submit,
    button(
      "获取提示",
      async () => {
        const h = await api("/assignments/" + data.assignment_id + "/hint", {});
        drawHints(h.hints);
      },
      "secondary",
    ),
  );
  form.append(actions);
  $("task").append(form);
  reveal("task");
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    run(async () => {
      const payload = Object.fromEntries(new FormData(form));
      const result = await api(
        "/assignments/" + data.assignment_id + "/submit",
        payload,
      );
      if (student !== $("studentSelect").value) return;
      clear($("task"));
      $("task").classList.add("hidden");
      const box = panel(resultNames[result.grade.result]);
      line(box, "答案", result.answer.join(" / "));
      line(box, "关键量", result.checkpoint.join(" / "));
      line(box, "解题过程", result.solution);
      line(box, "下一步", result.decision.reason);
      line(box, "评价边界", result.grade.limitation);
      if (result.suggested_probe)
        box.append(
          button("回查 · " + result.suggested_probe.name, () =>
            startProbe(result.suggested_probe.id),
          ),
        );
      box.append(button("继续训练", () => nextTask(pid), "secondary"));
      clear($("feedback"));
      $("feedback").append(box);
      reveal("feedback");
      await refresh();
    }, submit);
  });
}
document
  .querySelectorAll("nav button")
  .forEach((b) => (b.onclick = () => openPage(b.dataset.page)));
document
  .querySelectorAll("[data-open]")
  .forEach((b) => (b.onclick = () => openPage(b.dataset.open)));
$("newStudent").onclick = () => $("studentDialog").showModal();
$("cancelStudent").onclick = () => $("studentDialog").close();
$("studentForm").onsubmit = (e) => {
  e.preventDefault();
  run(async () => {
    const s = await api(
      "/students",
      Object.fromEntries(new FormData(e.target)),
    );
    $("studentDialog").close();
    e.target.reset();
    resetStudentViews();
    await loadStudents(s.id);
  });
};
$("studentSelect").onchange = () =>
  run(async () => {
    clear($("task"));
    $("task").classList.add("hidden");
    clear($("feedback"));
    clear($("diagnosisResult"));
    clear($("draftResult"));
    clear($("draftList"));
    clear($("probe"));
    $("diagnosisForm").reset();
    $("draftForm").reset();
    await refresh();
    if (!$("teacher").classList.contains("hidden")) await loadDrafts();
  });
$("example").onclick = () => {
  const f = $("diagnosisForm");
  f.elements.problem.value = "已知 f(x)=x³−3x，在区间 [0, 2] 上求最小值。";
  f.elements.attempt.value =
    "f'(x)=3x²−3，令 f'(x)=0 得 x=1，所以 x=1 时取得最大值。";
};
$("diagnosisForm").onsubmit = (e) => {
  e.preventDefault();
  run(async () => {
    const student = sid();
    const d = await api(
      "/students/" + student + "/diagnoses",
      Object.fromEntries(new FormData(e.target)),
    );
    if (student !== $("studentSelect").value) return;
    showDiagnosis(d);
    reveal("diagnosisResult");
    await refresh();
  }, e.submitter);
};
$("planForm").onsubmit = (e) => {
  e.preventDefault();
  run(async () => {
    await api("/students/" + sid() + "/plans", {
      target: $("targetSelect").value,
    });
    await refresh();
  }, e.submitter);
};
$("draftForm").onsubmit = (e) => {
  e.preventDefault();
  run(async () => {
    await api("/students/" + sid() + "/drafts", {
      target: $("draftTarget").value,
      instruction: e.target.elements.instruction.value,
    });
    await loadDrafts();
    say("草案已保存，请逐项复核后再入库。");
  }, e.submitter);
};
window.addEventListener("DOMContentLoaded", () => run(init));
