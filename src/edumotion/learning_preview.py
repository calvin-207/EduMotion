"""Offline learner preview: explicit navigation and explanatory practice."""
from html import escape
from typing import Any


def learning_controls(exercises: list[dict[str, Any]]) -> tuple[str, str]:
    header = ('<nav class="navbar" aria-label="学习步骤">'
              '<button type="button" id="prev">上一步</button>'
              '<strong id="progress" aria-live="polite">学习步骤</strong>'
              '<button type="button" id="next">下一步</button></nav>')
    sections = []
    for question in exercises:
        options = question["options"]
        correct = question["correct_index"]
        if not isinstance(correct, int) or isinstance(correct, bool) or not 0 <= correct < len(options):
            raise ValueError("invalid correct_index")
        choices = "".join(
            f'<button type="button" class="choice" data-correct="{str(i == correct).lower()}" '
            f'aria-pressed="false">{escape(str(option))}</button>'
            for i, option in enumerate(options)
        )
        sections.append(
            f'<fieldset><legend>{escape(question["question"])}</legend>{choices}'
            '<p class="feedback" role="status"></p>'
            f'<template class="explanation">{escape(question["explanation"])}</template></fieldset>'
        )
    footer = ('<section class="practice"><h2>自己试一试</h2><p>先独立选择，再看解析。</p>'
              + "".join(sections) + '<p id="score" aria-live="polite"></p></section>')
    footer += """<script>
(() => {
 const pages = [...document.querySelectorAll(".scene-card,.practice")];
 let index = 0;
 const prev = document.querySelector("#prev"), next = document.querySelector("#next");
 const progress = document.querySelector("#progress");
 function show() {
   pages.forEach((page,i) => page.hidden = i !== index);
   progress.textContent = (index+1) + " / " + pages.length + (index===pages.length-1 ? " · 练习" : " · 学习");
   prev.disabled = index===0;
   next.disabled = index===pages.length-1;
 }
 prev.addEventListener("click",()=>{if(index>0){index--;show();}});
 next.addEventListener("click",()=>{if(index<pages.length-1){index++;show();}});
 const groups = [...document.querySelectorAll(".practice fieldset")];
 for(const group of groups) for(const choice of group.querySelectorAll(".choice")) {
   choice.addEventListener("click",()=>{
     for(const other of group.querySelectorAll(".choice")) other.setAttribute("aria-pressed","false");
     choice.setAttribute("aria-pressed","true");
     const correct=choice.dataset.correct==="true";
     group.dataset.solved=String(correct);
     const feedback=group.querySelector(".feedback");
     feedback.textContent=correct ? "答对了！"+group.querySelector(".explanation").content.textContent : "再想一想："+group.querySelector(".explanation").content.textContent;
     document.querySelector("#score").textContent="当前答对 "+groups.filter(g=>g.dataset.solved==="true").length+" / "+groups.length+" 道";
   });
 }
 show();
})();
</script>"""
    return header, footer
