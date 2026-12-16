"use strict";
let graphInfo,
  selectedTopic = "",
  searchVersion = 0;
function resetStudentViews() {
  for (const id of [
    "diagnosisResult",
    "feedback",
    "task",
    "draftList",
    "draftResult",
    "probe",
  ])
    clear($(id));
  $("task").classList.add("hidden");
  $("diagnosisForm").reset();
  $("draftForm").reset();
}
function renderHome() {
  const next = profile?.next_plan;
  const history = profile?.probes || [];
  const ongoing = profile?.resume_probe;
  $("heroLabel").textContent = profile
    ? profile.student.name + " · " + (profile.student.goal || "个性化学习")
    : "高考数学 · 自适应训练";
  $("heroTitle").textContent = ongoing
    ? "继续验证 · " + ongoing.name
    : next
      ? next.name
      : "先找出卡在哪里";
  $("heroSubtitle").textContent = ongoing
    ? ongoing.reason
    : next
      ? stageNames[next.stage] + " · " + next.reason
      : "从一道错题出发，沿知识图谱验证前置能力。";
  $("heroAction").textContent = ongoing
    ? "继续诊断"
    : next
      ? "进入下一题"
      : profile
        ? "录入一道错题"
        : "用示例学生体验";
  $("heroAction").onclick = () =>
    run(async () => {
      if (ongoing) return startProbe(ongoing.root);
      if (next) {
        openPage("training");
        return nextTask(next.id);
      }
      if (!profile) {
        const demo = await api("/students", {
          name: "示例学生",
          grade: "高二",
          goal: "提升导数与最值综合应用",
        });
        await loadStudents(demo.id);
        $("example").click();
      }
      openPage("diagnosis");
    }, $("heroAction"));
  clear($("probeHistory"));
  if (history.length) {
    const box = panel("知识点验证记录");
    for (const h of history.slice(0, 15)) {
      const label = { open: "待作答", pass: "单次通过", retry: "需回查" }[
        h.status
      ];
      const row = el("div", undefined, "plan-row");
      const title = el("p", h.name + " · " + label);
      title.append(
        el("small", new Date(h.date).toLocaleString() + "  " + h.reason),
      );
      row.append(
        title,
        button("查看路径", () => startProbe(h.root), "secondary"),
      );
      box.append(row);
    }
    $("probeHistory").append(box);
  }
}
function plot() {
  const c = $("plot").getContext("2d");
  c.strokeStyle = "#a1c5b379";
  c.lineWidth = 2;
  const x = (t) => 300 + t * 77,
    y = (t) => 267 - t * 64;
  function line(a, b, u, v) {
    c.beginPath();
    c.moveTo(a, b);
    c.lineTo(u, v);
    c.stroke();
  }
  line(40, y(0), 595, y(0));
  line(x(0), 35, x(0), 355);
  c.strokeStyle = "#d6eebd";
  c.lineWidth = 5;
  c.beginPath();
  for (let i = -320; i <= 320; i++) {
    const t = i / 100;
    c.lineTo(x(t), y((t * t) / 2 - 1.5));
  }
  c.stroke();
  c.fillStyle = "#fff";
  c.font = "italic 30px Georgia";
  c.fillText("x", 590, 300);
  c.fillText("y", 267, 47);
  c.fillStyle = "#d6eebd";
  c.font = "italic 31px Georgia";
  c.fillText("f(x)", 448, 80);
  for (const t of [-Math.sqrt(3), 0, Math.sqrt(3)]) {
    c.beginPath();
    c.arc(x(t), y((t * t) / 2 - 1.5), 8, 0, 2 * Math.PI);
    c.fill();
  }
}
async function initGraph() {
  plot();
  graphInfo = await api("/graph");
  $("mapMeta").textContent =
    graphInfo.nodes + " 个知识点 · " + graphInfo.edges + " 条先修关系";
  if (graphInfo.external) {
    for (const [v, n] of [
      ["high", "高中扩展库"],
      ["external", "全部扩展库"],
    ]) {
      const option = el("option", n);
      option.value = v;
      $("topicScope").append(option);
    }
    const src = graphInfo.source;
    const a = el("a", src.author + "/" + src.title);
    a.href = src.url;
    const license = el("a", src.license);
    license.href = src.license_url;
    $("credit").append("扩展数据来自 ", a, " · ", license, " · " + src.changes);
  } else
    $("credit").textContent =
      "当前为自编诊断库。可按项目文档加载 cn-math-taxonomy 扩展库。";
  $("topicSearch").oninput = $("topicScope").onchange = () => run(searchTopics);
  await searchTopics("derivative.extreme");
}
async function searchTopics(preferred) {
  const version = ++searchVersion;
  const q = $("topicSearch").value;
  const scope = $("topicScope").value;
  const topics = await api(
    "/topics?limit=1000&scope=" + scope + "&q=" + encodeURIComponent(q),
  );
  if (version !== searchVersion) return;
  const host = $("topicList");
  clear(host);
  clear($("topicDetail"));
  if (!topics.length) {
    empty(host, "暂无匹配的知识点");
    return;
  }
  for (const t of topics) {
    const b = button(t.name, () => showTopic(t.id));
    b.dataset.topic = t.id;
    b.append(el("small", t.grade === 0 ? "自编 · " + t.chapter : t.chapter));
    host.append(b);
  }
  await showTopic(
    topics.some((t) => t.id === preferred) ? preferred : topics[0].id,
  );
}
async function showTopic(id) {
  selectedTopic = id;
  const t = await api("/topics/" + encodeURIComponent(id));
  if (selectedTopic !== id) return;
  for (const b of document.querySelectorAll("[data-topic]"))
    b.classList.toggle("chosen", b.dataset.topic === id);
  const box = $("topicDetail");
  clear(box);
  box.append(el("small", t.chapter), el("h2", t.name));
  if (t.description) box.append(el("p", t.description));
  for (const c of t.mastery_criteria || []) box.append(el("div", "• " + c));
  const grid = el("div", undefined, "path-grid"),
    left = el("div"),
    right = el("div");
  left.append(el("span", "前置知识", "caption"));
  right.append(el("span", "当前目标", "caption"));
  if (!t.prerequisites.length) left.append(el("small", "没有列出的前置知识"));
  for (const x of t.prerequisites) {
    const b = button(
      x.name,
      () => showTopic(x.id),
      x.strength === "soft" ? "soft" : "",
    );
    b.append(el("small", x.strength === "soft" ? " · 参考" : " · 强先修"));
    left.append(b);
  }
  right.append(el("strong", t.name));
  grid.append(left, el("span", "→"), right);
  box.append(grid);
  if (t.dependents.length) {
    const d = el("details");
    d.append(el("summary", "后续关联 · " + t.dependents.length));
    for (const x of t.dependents)
      d.append(button(x.name, () => showTopic(x.id), "secondary"));
    box.append(d);
  }
  if (t.ancestors.length) {
    const d = el("details");
    d.append(el("summary", "回看前四层强先修"));
    for (const a of t.ancestors)
      d.append(
        button(
          "第 " + a.depth + " 层 · " + a.name,
          () => showTopic(a.id),
          "secondary",
        ),
      );
    box.append(d);
  }
  const actions = el("div", undefined, "actions");
  actions.append(button("开始知识点诊断", () => startProbe(t.id)));
  if (t.track)
    actions.append(
      button("进入专题训练", () => takeTrack(t.track), "secondary"),
    );
  if (t.source)
    actions.append(
      button("教师审题 · " + t.questions, () => reviewTopic(t.id), "secondary"),
    );
  if (!t.source) {
    actions.append(
      button(
        "导出 EduMotion 任务",
        () => {
          const grade =
            { 高一: 10, 高二: 11, 高三: 12 }[profile?.student.grade] || 11;
          const a = el("a");
          a.href =
            "/api/topics/" +
            encodeURIComponent(id) +
            "/edumotion?grade=" +
            grade;
          a.download = "";
          a.click();
        },
        "secondary",
      ),
    );
  }
  box.append(actions);
}
async function takeTrack(target) {
  const plan = await api("/students/" + sid() + "/plans", { target });
  await refresh();
  openPage("training");
  await nextTask(plan.id);
}
function reveal(id) {
  $(id).scrollIntoView({ block: "start", behavior: "instant" });
}
async function startProbe(root) {
  const student = sid(),
    p = await api(
      "/students/" + student + "/probes/" + encodeURIComponent(root),
      {},
    );
  if ($("studentSelect").value !== student) return;
  openPage("map");
  if (p.topic) await showTopic(p.topic.id);
  clear($("probe"));
  const box = panel(p.topic?.name || "本轮验证完成");
  $("probe").append(box);
  if (p.status) {
    box.append(el("p", p.reason, "notice"));
    if (p.status === "needs_review")
      box.append(button("审核本节点题目", () => reviewTopic(p.topic.id)));
    const target = p.target || p.topic?.track;
    if (target) box.append(button("进入专题训练", () => takeTrack(target)));
  } else {
    box.append(
      el("small", p.route.map((t) => t.name).join(" → ")),
      el("p", p.reason, "muted"),
      el("p", p.question.prompt, "task-title"),
    );
    const form = el("form"),
      answer = el(p.question.type === "choice" ? "select" : "input");
    answer.required = true;
    answer.name = "probeAnswer";
    answer.setAttribute("aria-label", "诊断答案");
    if (p.question.type === "choice") {
      for (const c of [{ key: "", text: "请选择" }, ...p.question.choices]) {
        const option = el("option", c.key + " " + c.text);
        option.value = c.key;
        answer.append(option);
      }
    } else answer.placeholder = "填写数值或分数";
    const submit = el("button", "验证答案");
    submit.type = "submit";
    form.className = "actions";
    form.append(answer, submit);
    box.append(form);
    form.onsubmit = (e) => {
      e.preventDefault();
      run(async () => {
        const r = await api("/probes/" + p.id + "/submit", {
          answer: answer.value,
        });
        if ($("studentSelect").value !== student) return;
        form.remove();
        box.append(
          el(
            "p",
            r.correct ? "本题通过" : "本题尚未通过",
            r.correct ? "notice success" : "notice",
          ),
        );
        line(box, "参考答案", r.answer);
        line(box, "讲解", r.explanation);
        line(box, "下一步", r.reason);
        if (r.next)
          box.append(
            button("继续验证 · " + r.next.name, () => startProbe(root)),
          );
        else if (r.target)
          box.append(button("进入专题训练", () => takeTrack(r.target)));
        await refresh();
        reveal("probe");
      }, submit);
    };
  }
  await refresh();
  reveal("probe");
}
function confirmForm(labels, handler, withStage = false) {
  const f = el("form");
  if (withStage) {
    const select = el("select");
    select.name = "stage";
    select.setAttribute("aria-label", "入库阶段");
    for (const [key, name] of Object.entries(stageNames)) {
      const o = el("option", name);
      o.value = key;
      select.append(o);
    }
    f.append(select);
  }
  for (const [key, caption] of labels) {
    const lab = el("label", caption),
      input = el("input");
    input.name = key;
    input.required = true;
    lab.append(input);
    f.append(lab);
  }
  const lab = el("label", "我已独立核对题意、解法与答案，确认适合训练");
  const check = el("input");
  check.type = "checkbox";
  check.required = true;
  lab.prepend(check);
  const b = el("button", "审核通过并入库");
  b.type = "submit";
  f.append(lab, b);
  f.onsubmit = (e) => {
    e.preventDefault();
    run(
      () =>
        handler({
          ...Object.fromEntries(new FormData(f)),
          confirmed: check.checked,
        }),
      b,
    );
  };
  return f;
}
async function reviewTopic(id) {
  const t = await api("/topics/" + id);
  const items = await api("/teacher/topics/" + id + "/questions");
  openPage("teacher");
  clear($("reviewList"));
  const host = panel("扩展库审核 · " + t.name);
  host.append(
    el(
      "p",
      "上游内容未经过本系统的数学验证。审核后，此题将对本机所有学生的知识点诊断可用。",
      "muted",
    ),
  );
  host.append(
    button(
      "返回知识图谱",
      () => {
        openPage("map");
        return showTopic(id);
      },
      "secondary",
    ),
  );
  for (const q of items) {
    const box = tile(
      q.prompt,
      q.approved
        ? "已审核"
        : q.eligible
          ? "待教师审核"
          : "仅供教师参考，不支持自动评判",
    );
    for (const x of q.choices || []) line(box, x.key, x.text);
    line(box, "参考答案", q.answer);
    line(box, "上游解析", q.explanation);
    if (q.eligible && !q.approved)
      box.append(
        confirmForm([["answer", "独立核对后填写答案"]], async (data) => {
          await api("/teacher/questions/" + q.id + "/approve", {
            ...data,
            digest: q.digest,
          });
          await reviewTopic(id);
        }),
      );
    host.append(box);
  }
  const src = t.source;
  const link = el("a", src.author + "/" + src.title + " · " + src.license);
  link.href = src.url;
  host.append(link, el("small", src.changes));
  $("reviewList").append(host);
  reveal("reviewList");
}
async function loadDrafts() {
  const host = $("draftList");
  clear(host);
  if (!$("studentSelect").value) return;
  const student = sid(),
    drafts = await api("/students/" + student + "/drafts");
  if (student !== $("studentSelect").value) return;
  clear(host);
  for (const record of drafts) {
    const p = panel(
      record.approved_id ? "已审核 · 原创训练题" : "待教师审核 · 原创草案",
    );
    for (const [key, label] of Object.entries({
      stem: "题面",
      target: "知识路径",
      purpose: "训练目的",
      difficulty: "难度维度",
      hints: "提示",
      answer_label: "作答字段",
      answer: "参考答案",
      check_label: "关键量字段",
      check_answer: "关键量答案",
      checkpoint: "评分依据",
      solution: "解析",
      validation: "验证",
      limitations: "限制",
    })) {
      const value = record.payload[key];
      line(p, label, Array.isArray(value) ? value.join("；") : value);
    }
    if (!record.approved_id)
      p.append(
        confirmForm(
          [
            ["answer", "独立核对参考答案"],
            ["checkpoint", "独立核对关键量"],
          ],
          async (data) => {
            await api("/drafts/" + record.id + "/approve", data);
            await loadDrafts();
            await refresh();
          },
          true,
        ),
      );
    host.append(p);
  }
}
