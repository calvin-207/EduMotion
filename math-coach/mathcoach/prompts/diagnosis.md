# 错题诊断任务
根据题目和学生原始作答输出对象：
{"concepts":["最多 8 个简明中文知识点名称，精确到方法和子知识点，供本地图谱检索"],"solution":"严谨可复核的解法（含关键思维转折）","first_error":"首个可确认错误；无证据写未确认","findings":[{"kind":"概念/前置/连接/路径/策略/边界/计算/迁移/其他","observation":"可观察事实","evidence":"逐字引用原始学生作答的非空片段，无片段留空","confidence":"observed 或 hypothesis","gap":"潜在能力缺漏","repair":"针对性修复与诊断验证","target_id":"提供的知识目录中的 ID 或 null"}],"teaching":"面向学生的原理讲解、正反例及可迁移方法","recommendations":["后续训练建议（按优先级）"]}
observed 只能表示直接观察到的错误表现，根因仍需验证；evidence 必须逐字匹配原始作答。没有作答则全部 confidence=hypothesis，first_error=未确认。目录是有限种子题库，无法映射时 target_id=null，不要强行匹配。

recent_checks 为该学生最近独立检测的摘要，只能用于建议后续验证，不能据此凭空补全当前错因。指出首次可确认错误，区分“不会用”和“条件不成立”。
