# 可选数学图谱与题库

来源为 [xiaoyang111222 / cn-math-taxonomy](https://github.com/xiaoyang111222/cn-math-taxonomy/tree/57dfbb9c903aeee37d27aefb5b25e3044a7d52d2)。上游发布的是数据与工具。本模块自行实现图谱检索、训练路由、审核与用户界面。

## 使用前核对

阅读[上游声明](https://github.com/xiaoyang111222/cn-math-taxonomy/blob/57dfbb9c903aeee37d27aefb5b25e3044a7d52d2/README.md)、[许可证](https://github.com/xiaoyang111222/cn-math-taxonomy/blob/57dfbb9c903aeee37d27aefb5b25e3044a7d52d2/LICENSE)和[题库说明](https://github.com/xiaoyang111222/cn-math-taxonomy/blob/57dfbb9c903aeee37d27aefb5b25e3044a7d52d2/docs/questions.md)。上游标注 CC BY-NC 4.0，要求署名，商业使用需单独获得授权。本仓库不随附其知识点文本、题目、答案、生成脚本或转换后的索引。未获得商用授权时，请将付费产品与该扩展数据分开。

上游提示高中题未做盲解，先修关系和掌握标准需教师核对。本地审核按题目摘要绑定。只有题干、答案、选项与解析等规范化内容一致，历史审核才有效。此流程用于内容质量管理，不能替代用户鉴权。

## 本地导入

在已安装 MathCoach 的虚拟环境中，从 math-coach 目录执行。先将数据检出到项目以外，以下命令使用主仓库外的同级目录。

```bash
git clone --filter=blob:none --no-checkout https://github.com/xiaoyang111222/cn-math-taxonomy.git ../../cn-math-taxonomy
git -C ../../cn-math-taxonomy checkout --detach 57dfbb9c903aeee37d27aefb5b25e3044a7d52d2
python -m mathcoach.taxonomy ../../cn-math-taxonomy
export MATHCOACH_TAXONOMY="$PWD/.local/taxonomy.json"
python -m mathcoach
```

PowerShell 可用 `$env:MATHCOACH_TAXONOMY = (Resolve-Path .local/taxonomy.json).Path`。停止服务并清空变量可返回自编模式。建议针对不同来源设置独立数据库，停用数据源后原数据库仍保存该模式下的个人记录与部分诊断标签。

导入器核对三份 Git 文件摘要。它仅解析 JSON，不运行上游 Python 或题目的 verify 表达式。保留名称、领域、章节、能力标准、课标索引等字段，按 cnm_ 前缀筛选数学，去除与诊断无关的字段，重建本地检索和先修索引。结构检查包含唯一 ID、重复边、悬空引用、无环性及题目归属。若更新上游版本，先复核结构、许可和统计，更新摘要和集成测试后再导入。

## 实测结果

按上述提交的文件直接统计。与上游 README 的概览可能不一致。

| 统计项 | 数量 |
| --- | ---: |
| 数学节点 | 883 |
| 其中高中节点 | 271 |
| 强先修 / 弱关联 | 1,241 / 243 |
| 数学题目 | 3,700 |
| 可进入逐题审核的单值数值题 / 单选题 | 2,409 / 1,115 |
| 仅供参考的多值、短答、自评题 | 176 |

启用后图谱页显示合计 909 个节点和 1,506 条关系，含 26 个自编节点。数据中的 grade 10–14 代表教材册次，界面按原章节显示，不将其解释为学生年级。上游自编的课标索引也不作为官方原文。

## 用一条真实路径验收

1. 新建匿名学生，进入「知识图谱」，搜索 `cnm_h227`。选择查看强先修、弱关联和候选题。
2. 尚无审核记录时，启动诊断应提示教师审题。先独立求解，核对原题、答案、解析，选择单题确认。该授权对本机全部档案有效。
3. 回到原节点开始检测。若答错且没有近期通过证据，系统会沿强边推荐 `cnm_h226`。弱边 `cnm_h034` 只作参考。
4. 审核前置题并安排作答。通过后沿原路径返回，原目标需另一道已审新题。没有新题时会明确提示补题，不能用已做过的题自动判为掌握。

自动图谱回查适用于有合格题目的各级节点。只有显式配置映射的节点能转到八个自编专题。扩展库内容不随微课导出，也不会被程序自动打包发给模型。手动粘贴到输入框的内容仍按当前模型设置处理。
