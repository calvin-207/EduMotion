# EduMotion 数学动画组件

本目录记录可复用、确定性渲染的教学组件。数学图形、数位、数量、单位和公式必须由程序生成，不依赖生成式图像猜测。

## 已实现组件

| 组件 | 用途 | 关键属性 |
|---|---|---|
| PlaceValue | 四位分级与数位展示 | focus |
| TenThousandGrid | 一万个一万的分组模型 | groups、items_per_group、value_per_item、total |
| DailyCountCalendar | 天数折算成年数 | days、years |
| Clock | 秒数折算成年数 | seconds、years |
| QuizPrompt | 问题、选项和答案揭晓 | question、options、answer? |
| SummaryCard | 回顾不超过三条核心结论 | items |

组件当前由 `src/edumotion/composition.py` 生成，必须通过 `tests/test_composition.py` 中的数学一致性测试。

| DigitTable | 数位与占位零 | number、focus_place |
| CompareNumbers | 比较大小 | left、right |
| NumberLine | 近似数 | low、high、value |
| UnitExchange | 计数单位组合 | unit、count |
| MathSteps | 分步算式 | steps |

## 计划扩展

- ArithmeticLongMultiplication
- ArithmeticLongDivision
- Angle
- Triangle
- ParallelLines
- BarChart
- MeanModel
- UnitConversion
- ShoppingTotal

计划组件在完成代码、props契约、视觉快照和测试之前，不得写入正式分镜。
