"""可复现的原创题库构造。短答+关键中间量，非自由证明评分。"""

import json
from fractions import Fraction as F
from math import comb
from pathlib import Path

bank = []


def add(
    target, stage, i, stem, answer_label, answer, check_label, check, hints, solution
):
    bank.append(
        {
            "id": f"{target}-{stage}-{i}",
            "target": target,
            "stage": stage,
            "stem": stem,
            "answer_label": answer_label,
            "answer": [str(answer)],
            "check_label": check_label,
            "check": [str(check)],
            "hints": hints,
            "solution": solution,
            "source": "原创训练题（参数化构造）",
            "difficulty": {
                "diagnostic": 1,
                "repair": 1,
                "independent": 2,
                "connection": 3,
                "transfer": 4,
                "review": 3,
            }[stage],
        }
    )


# Each stage offers two different items; arithmetic parameters also create alternate variants.
for stage, vals in {
    "diagnostic": [(2, 3), (3, 2)],
    "repair": [(1, 4), (-2, 1)],
    "independent": [(4, -2), (-3, 5)],
    "connection": [(2, -3), (-2, -5)],
    "transfer": [(5, 2), (-4, 3)],
    "review": [(6, -1), (-5, -2)],
}.items():
    for i, (h, k) in enumerate(vals, 1):
        f = f"(x{-h:+d})²{k:+d}".replace("-", "−")
        if stage in ("diagnostic", "repair", "independent"):
            add(
                "quadratic",
                stage,
                i,
                f"函数 f(x)={f}，x 为任意实数。求最小值，并写出取得最小值的 x。",
                "最小值",
                k,
                "取到最小值的 x",
                h,
                ["平方项的最小值是多少？", "令括号内等于 0。"],
                f"平方项非负，在 x={h} 时取 0，故最小值为 {k}。",
            )
        elif stage == "connection":
            lo = h + 1
            hi = h + 3
            m = k + 1
            add(
                "quadratic",
                stage,
                i,
                f"f(x)={f}，x∈[{lo},{hi}]。求区间最小值及取到它的 x。",
                "最小值",
                m,
                "取到最小值的 x",
                lo,
                ["先看顶点是否在区间内。", "区间位于顶点右侧；函数在该区间递增。"],
                f"顶点 x={h} 不在区间内，右侧递增；x={lo} 时最小值 {m}。",
            )
        else:
            # inequality parameter expressed in expanded form to remove direct template cue
            b = -2 * h
            c = h * h + k
            add(
                "quadratic",
                stage,
                i,
                f"设函数 C(x)=x²{b:+d}x{c:+d}。若要求对所有实数 x 均有 C(x)≥a，求 a 的最大值及达到该值的 x。",
                "a 的最大值",
                k,
                "等号成立的 x",
                h,
                ["将恒成立条件与函数最小值联系起来。", "配方后观察顶点。"],
                f"C(x)={f}≥{k}，等号在 x={h}。因此 a≤{k}，最大值 {k}。",
            )

for stage, vals in {
    "diagnostic": [2, 3],
    "repair": [1, 4],
    "independent": [5, 6],
    "connection": [7, 8],
    "transfer": [9, 10],
    "review": [11, 12],
}.items():
    for i, h in enumerate(vals, 1):
        if stage in ("diagnostic", "repair", "independent"):
            add(
                "derivative",
                stage,
                i,
                f"设 f(x)=x³/3−{h if h != 1 else ''}x²。求正的驻点 x，并计算 f'(1)。",
                "正驻点 x",
                2 * h,
                "f'(1)",
                1 - 2 * h,
                ["先对两个幂函数分别求导。", "把导数中的公因式 x 提出来，分别求零点。"],
                f"f'(x)=x²−{2 * h}x；正根为 {2 * h}，f'(1)={1 - 2 * h}。",
            )
        elif stage == "connection":
            add(
                "derivative",
                stage,
                i,
                f"函数 f(x)=x³−{3 * h * h}x，x∈[0,{h + 1}]。求最小值及其对应 x。",
                "最小值",
                -2 * h**3,
                "取得最小值的 x",
                h,
                ["比较导数在区间内的符号。", "区间内只有一个导数零点，符号由负变正。"],
                f"f'=3(x−{h})(x+{h})，区间内先减后增，在 x={h} 取最小值 {-2 * h**3}。",
            )
        else:
            add(
                "derivative",
                stage,
                i,
                f"求实数 a 的最大值，使 x³−{3 * h * h}x≥a 对所有 x≥0 恒成立。写出等号成立的 x。",
                "a 的最大值",
                -2 * h**3,
                "等号成立的 x",
                h,
                ["转化为函数在半轴上的最小值。", "比较非负半轴上导数零点两侧的符号。"],
                f"令 g(x)=x³−{3 * h * h}x，g'=3(x²−{h * h})，在 [0,{h}] 递减、[{h},∞) 递增。最小值 {-2 * h**3} 在 x={h} 取得。",
            )

for stage, vals in {
    "diagnostic": [(2, 3), (3, 4)],
    "repair": [(1, 3), (2, 2)],
    "independent": [(4, 3), (5, 2)],
    "connection": [(3, 5), (4, 4)],
    "transfer": [(4, 5), (5, 6)],
    "review": [(6, 3), (3, 6)],
}.items():
    for i, (r, b) in enumerate(vals, 1):
        n = r + b
        if stage in ("diagnostic", "repair", "independent"):
            add(
                "probability",
                stage,
                i,
                f"袋中有 {r} 个红球、{b} 个蓝球，每个球均有独立编号。等可能地不放回抽取 2 个，不计顺序。求恰好一红一蓝的概率及全部可能的抽法数。",
                "概率（分数）",
                F(r * b, comb(n, 2)),
                "全部抽法数",
                comb(n, 2),
                ["分母是所有二元无序组合数。", "有利抽法有 r×b 种。"],
                f"所有抽法 C({n},2)={comb(n, 2)}；有利抽法 {r}×{b}={r * b}，概率 {F(r * b, comb(n, 2))}。",
            )
        else:
            den = comb(n, 2) - comb(b, 2)
            add(
                "probability",
                stage,
                i,
                f"共有 {r} 名甲组和 {b} 名乙组成员。等可能随机选出两位不同成员（不计顺序）。已知至少有一位甲组，求恰好一位甲组的条件概率，并给出条件下的样本数。",
                "条件概率（分数）",
                F(r * b, den),
                "条件样本数",
                den,
                [
                    "不能仍用全部两人组合数作为分母。",
                    "从所有组合中减去两人均为乙组的组合。",
                ],
                f"条件样本数 C({n},2)−C({b},2)={den}；交集有 {r * b} 种，概率 {F(r * b, den)}。",
            )

for stage, vals in {
    "diagnostic": [(2, 3), (3, 4)],
    "repair": [(1, 2), (2, 4)],
    "independent": [(4, 5), (3, 2)],
    "connection": [(5, 2), (6, 3)],
    "transfer": [(7, 3), (8, 4)],
    "review": [(9, 4), (10, 5)],
}.items():
    for i, (a, b) in enumerate(vals, 1):
        if stage in ("diagnostic", "repair", "independent"):
            t = -a * b
            add(
                "vector",
                stage,
                i,
                f"向量 u=({a},1)，v=({b},t)。若 u⊥v，求 t，并写出 u 的长度平方。",
                "t",
                t,
                "|u|²",
                a * a + 1,
                [
                    "垂直等价于数量积为零（这里向量均非零）。",
                    "坐标数量积等于对应分量乘积之和。",
                ],
                f"u·v={a * b}+t=0，t={t}；|u|²={a * a + 1}。",
            )
        else:
            # distance squared = (t-a)^2+b^2
            add(
                "vector",
                stage,
                i,
                f"平面动点 P(t,0) 位于 x 轴，定点 A({a},{b})。求 |PA|² 的最小值，并写出对应的 t。",
                "距离平方最小值",
                b * b,
                "对应的 t",
                a,
                ["把几何距离转化为坐标差的平方和。", "距离平方是关于 t 的二次函数。"],
                f"|PA|²=(t−{a})²+{b * b}；最小值 {b * b}，t={a}。",
            )


# Replace selected transfer/review variants with structurally distinct original questions.
def replace(target, stage, i, *args):
    bank[:] = [p for p in bank if p["id"] != f"{target}-{stage}-{i}"]
    add(target, stage, i, *args)


replace(
    "quadratic",
    "transfer",
    2,
    "抛物线 y=x²−6x+5 与水平直线 y=m 至少有一个公共点。求 m 的最小值，并求只产生一个公共点时该点的横坐标。",
    "m 的最小值",
    -4,
    "唯一交点横坐标",
    3,
    ["公共点对应方程的实数解。", "把二次函数配方，观察值域边界。"],
    "y=(x−3)²−4，值域为 [−4,∞)，因此 m≥−4；m=−4 时仅 x=3。",
)
replace(
    "quadratic",
    "review",
    2,
    "矩形周长为 16，设一边长 x，另一边长 8−x，0<x<8。求面积的最大值以及对应的 x。",
    "最大面积",
    16,
    "对应的 x",
    4,
    ["用一个变量表示面积。", "A=x(8−x)=−(x−4)²+16。"],
    "面积 A=x(8−x)=−(x−4)²+16，在 x=4（属于定义域）时取最大值 16。",
)
replace(
    "derivative",
    "transfer",
    2,
    "曲线 y=x³−3x 在 x=t (t>0) 处的切线与直线 y=9x+1 平行。求 t；再求切线与 y 轴交点的纵坐标。",
    "t",
    2,
    "截距",
    -16,
    ["平行意味着斜率相等。", "先用导数确定切点，然后代入点斜式。"],
    "f'(t)=3t²−3=9，t>0 得 t=2；f(2)=2，切线 y−2=9(x−2)，截距 −16。",
)
replace(
    "derivative",
    "review",
    2,
    "函数 h(x)=x³−12x+5，x∈[1,3]。求最小值并给出最小值处的 x。",
    "最小值",
    -11,
    "对应的 x",
    2,
    ["检查端点及区间内导数零点。", "h'(x)=3(x−2)(x+2)。"],
    "h'(x)在[1,2)为负、(2,3]为正，故 x=2 时最小值 8−24+5=−11。",
)
replace(
    "probability",
    "transfer",
    2,
    "从编号 1 到 6 的六张卡片中等可能不放回抽取两张，不计顺序。已知两张编号之和为奇数，求其中含编号 1 的概率，并写出条件样本数。",
    "条件概率",
    F(1, 3),
    "条件样本数",
    9,
    ["和为奇数意味着一奇一偶。", "条件下共有 3×3 种，其中编号1搭配任一偶数。"],
    "三奇三偶，条件样本数 9；含编号1的有3种，条件概率 1/3。",
)
replace(
    "probability",
    "review",
    2,
    "两枚公平骰子独立投掷各一次。已知点数之和为 8，求至少一枚为 5 的条件概率，并写出和为 8 的有序结果数。",
    "条件概率",
    F(2, 5),
    "条件样本数",
    5,
    [
        "注意两枚骰子可以区分，结果有序。",
        "和为8的结果为 (2,6)、(3,5)、(4,4)、(5,3)、(6,2)。",
    ],
    "条件样本空间5种，满足至少一枚为5的有2种，概率2/5。",
)
replace(
    "vector",
    "transfer",
    2,
    "已知 A(0,2)、B(4,0)、P(t,0)。若 PA 与 PB 垂直且 P≠B，求 t，并写出 PA 的长度平方。",
    "t",
    0,
    "|PA|²",
    4,
    ["写出 PA 与 PB 的坐标并令数量积为0。", "解出的两个根中需排除 P=B。"],
    "PA=(−t,2), PB=(4−t,0)，数量积 t(t−4)=0，且 P≠B 排除4，故 t=0；|PA|²=4。",
)
replace(
    "vector",
    "review",
    2,
    "已知 u=(2,1)、v=(1,−2)，令 w=u+tv。求 |w|² 的最小值，并写出对应的 t。",
    "长度平方最小值",
    5,
    "对应的 t",
    0,
    ["先判断 u·v 是否为0。", "展开 |u+tv|²；交叉项为0。"],
    "u·v=0，|u|²=|v|²=5，故 |w|²=5+5t²，t=0 时最小值5。",
)

# Additional tracks use different prompts for diagnosing, connecting and transferring.
for j, stage in enumerate(
    ("diagnostic", "repair", "independent", "connection", "transfer", "review")
):
    for i in (1, 2):
        a = 2 + j + i
        d = i + 1
        n = 5 + j + i
        last = a + (n - 1) * d
        total = n * (a + last) // 2
        if j < 2:
            add(
                "sequence",
                stage,
                i,
                f"等差数列首项为 {a}，第二项为 {a + d}。求第 {n} 项与公差。",
                "指定项的值",
                last,
                "公差",
                d,
                ["相邻两项之差相同。", "首项到第 n 项经历 n−1 个间隔。"],
                f"公差为 {a + d}−{a}={d}，第 {n} 项为 {a}+{n - 1}×{d}={last}。",
            )
        else:
            stem = f"等差数列首项为 {a}，公差为 {d}。"
            if j == 3 or j == 5:
                stem = f"等差数列第二项为 {a + d}，第五项为 {a + 4 * d}。"
            if j == 4:
                stem = f"剧场有 {n} 排座位，第一排 {a} 座，末排 {last} 座，每排比上一排多出同样数量的座位。"
            add(
                "sequence",
                stage,
                i,
                stem
                + (
                    "求总座位数和相邻两排座位数的增量。"
                    if j == 4
                    else f"求前 {n} 项的和及公差。"
                ),
                "总座位数" if j == 4 else f"前 {n} 项和",
                total,
                "公差",
                d,
                ["项的差除以序号差可得公差。", "首尾配对求和。"],
                f"公差 {d}，首项 {a}，第 {n} 项为 {last}。和为 {n}×({a}+{last})/2={total}。",
            )

        m = j * 2 + i
        r = 5 * m
        x = 1 + i
        y = j + 2
        if j < 3:
            expr = f"(x−{x})²+(y−{y})²={r * r}"
            if j == 2:
                expr = f"x²+y²−{2 * x}x−{2 * y}y+({x * x + y * y - r * r})=0"
            add(
                "circle",
                stage,
                i,
                f"已知圆 {expr}，求半径和圆心的横坐标。",
                "半径",
                r,
                "圆心横坐标",
                x,
                ["将圆方程化为两项平方和。", "右侧等于半径的平方。"],
                f"标准方程为 (x−{x})²+(y−{y})²={r * r}，圆心 ({x},{y})，半径 {r}。",
            )
        else:
            if j == 4:
                stem = f"一条直路 3x+4y={15 * m} 穿过圆形园区 x²+y²≤{r * r}，单位为米。求园区内路段长度和园心到直路的距离。"
            else:
                stem = f"直线 y={y + 3 * m} 与圆 (x−{x})²+(y−{y})²={r * r} 相交。求截得的弦长及圆心到直线的距离。"
            add(
                "circle",
                stage,
                i,
                stem,
                "长度",
                8 * m,
                "垂距",
                3 * m,
                ["连接圆心和弦中点。", "垂径定理与勾股定理给出半弦长。"],
                f"点到直线距离为 {3 * m}，小于半径 {r}。半弦长为 √({r}²−{3 * m}²)={4 * m}，故长度为 {8 * m}。",
            )

        u, v, w = [
            (3, 4, 5),
            (5, 12, 13),
            (8, 15, 17),
            (7, 24, 25),
            (20, 21, 29),
            (12, 35, 37),
        ][j]
        if i == 2:
            v = -v
        cosine = F(v, w)
        stem = f"α 为第{'一' if v > 0 else '二'}象限角，sin α={u}/{w}。"
        if j < 3:
            add(
                "trig",
                stage,
                i,
                stem + "求 cos α 和 cos²α。",
                "cos α",
                cosine,
                "cos²α",
                cosine**2,
                ["先用平方关系。", "注意余弦在所在象限的符号。"],
                f"cos²α=1−sin²α={cosine**2}。由象限确定符号，cos α={cosine}。",
            )
        else:
            val = 2 * F(u, w) * cosine
            expr = "(sin α+cos α)²" if j == 4 else "sin 2α"
            add(
                "trig",
                stage,
                i,
                stem + f"求 {expr} 及 cos α。",
                expr,
                val + (j == 4),
                "cos α",
                cosine,
                ["平方关系和象限先确定余弦。", "sin 2α=2sin α cos α，平方和为 1。"],
                f"cos α={cosine}，2sin α cos α={val}，故 {expr}={val + (j == 4)}。",
            )

        b = 2 + i
        k = j + 1
        if j < 3:
            add(
                "log",
                stage,
                i,
                f"解 log_{b}(x−{k})={i + 1}（下标表示底数）。写出 x 及定义域 x>c 中的 c。",
                "x",
                k + b ** (i + 1),
                "c",
                k,
                ["真数必须大于 0。", "把对数式写成指数式。"],
                f"x>{k}，x−{k}={b} 的 {i + 1} 次方，故 x={k + b ** (i + 1)}，满足条件。",
            )
        else:
            m = b * b - 1
            eq = f"log_{b}(x−{k})+log_{b}(x−{k}+{m})=2"
            if j == 4:
                eq = f"log_{b}(x−{k})=2−log_{b}(x−{k}+{m})"
            add(
                "log",
                stage,
                i,
                f"解方程 {eq}（下标表示底数）。写出有效解及合并对数后所得二次方程中被舍弃的 x。",
                "有效解",
                k + 1,
                "舍弃的根",
                k - b * b,
                ["先取两个真数条件的交集。", "令 t=x−k，得到 t(t+b²−1)=b²。"],
                f"设 t=x−{k}>0，合并后 (t−1)(t+{b * b})=0，保留 t=1，故 x={k + 1}，舍弃 x={k - b * b}。",
            )

if __name__ == "__main__":
    Path(__file__).with_name("bank.json").write_text(
        json.dumps(bank, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
