"""Deterministic math diagrams shared by review and HyperFrames."""
from html import escape
from typing import Any

UNITS = ("个", "十", "百", "千", "万", "十万", "百万", "千万", "亿", "十亿", "百亿", "千亿")


def _integer(value: Any) -> int:
    if isinstance(value, bool) or not str(value).isascii() or not str(value).isdigit():
        raise ValueError("expected a nonnegative integer")
    n = int(value)
    if n >= 10**12:
        raise ValueError("number too large for the elementary diagram")
    return n


def _text(value: Any) -> str:
    return escape(str(value), quote=True)


def _svg(body: str, label: str) -> str:
    return ('<svg viewBox="0 0 960 300" width="100%" style="max-height:100%;display:block" '
            'role="img" aria-label="' + _text(label) + '" xmlns="http://www.w3.org/2000/svg">'
            '<g font-family="inherit" text-anchor="middle">' + body + '</g></svg>')


def _label(x, y, value, size=30, fill="#24334b", weight=700):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}">{_text(value)}</text>'


def _box(x, y, w, h, fill="#edf2ff", stroke="#c6d3ed"):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'


def render_math_visual(component: str, props: dict[str, Any]) -> str:
    if component == "DigitTable":
        number = str(_integer(props["number"]))
        focus = props.get("focus_place")
        if focus is not None and focus not in UNITS[:len(number)]:
            raise ValueError("focus_place outside displayed digits")
        cell = min(110, 880 / len(number))
        left = (960 - len(number) * cell) / 2
        body = ""
        for i, digit in enumerate(number):
            x = left + i * cell
            unit = UNITS[len(number)-1-i]
            selected = unit == focus
            body += _box(x+3, 54, cell-6, 145, "#fff1cc" if selected else "#edf2ff")
            body += _label(x+cell/2, 99, unit+"位", min(27, cell*.29))
            body += _label(x+cell/2, 171, digit, 48, "#245bc2")
        body += _label(480, 258, props.get("caption", "同一个数字，数位不同，表示的大小也不同"), 27)
        return _svg(body, "数位表")
    if component == "CompareNumbers":
        a, b = _integer(props["left"]), _integer(props["right"])
        sa, sb = str(a), str(b)
        symbol = ">" if a > b else "<" if a < b else "="
        difference = next((i for i,(x,y) in enumerate(zip(sa,sb)) if x != y), None) if len(sa)==len(sb) else None
        body = ""
        for text, y in ((sa, 78), (sb, 186)):
            width = min(82, 780 / max(len(sa),len(sb)))
            left = 480 - len(text)*width/2
            for i,digit in enumerate(text):
                x = left+i*width
                body += _box(x+3,y-51,width-6,76,"#fff1cc" if i==difference else "#edf2ff")
                body += _label(x+width/2,y,digit,43,"#245bc2")
        body += _label(480, 274, f"{a} {symbol} {b}", 38, "#245bc2")
        return _svg(body,"整数大小比较")
    if component == "NumberLine":
        low, high, value = (_integer(props[key]) for key in ("low","high","value"))
        if not low <= value <= high or high <= low or (high-low)%2:
            raise ValueError("invalid number line interval")
        middle = (low+high)//2
        x = 100 + 760*(value-low)/(high-low)
        body = '<path d="M100 150 H860" stroke="#32486c" stroke-width="5" stroke-linecap="round"/>'
        for point,pos in ((low,100),(middle,480),(high,860)):
            body += f'<path d="M{pos} 137 V163" stroke="#32486c" stroke-width="3"/>'
            body += _label(pos,204,point,27)
        body += f'<path d="M{x} 75 V139" stroke="#e19d22" stroke-width="4" stroke-dasharray="6 5"/><circle cx="{x}" cy="150" r="11" fill="#e19d22"/>'
        body += _label(x,59,value,30,"#925400")
        if props.get("reveal", True):
            nearest = high if value >= middle else low
            body += _label(480,267,f"按四舍五入：{value} ≈ {nearest}",32,"#245bc2")
        return _svg(body,"四舍五入数轴")
    if component == "UnitExchange":
        unit = _integer(props["unit"])
        count = _integer(props.get("count",10))
        if not 1 <= count <= 10 or unit == 0:
            raise ValueError("unit exchange supports one to ten positive groups")
        body = ""
        for i in range(count):
            x = 45+(i%5)*113
            y = 40+(i//5)*83
            body += _box(x,y,105,69)
            body += _label(x+52,y+44,unit,23,"#245bc2")
        body += _label(665,120,"=",48)
        body += _box(705,67,210,91,"#fff1cc")
        body += _label(810,122,unit*count,39,"#925400")
        body += _label(480,258,f"{count} × {unit} = {count*unit}",36)
        return _svg(body,"计数单位组合")
    if component == "MathSteps":
        steps = props["steps"]
        if not isinstance(steps,list) or not 1 <= len(steps) <= 3 or any(len(str(s))>32 for s in steps):
            raise ValueError("one to three short math steps required")
        body = ""
        for i,step in enumerate(steps):
            y=22+i*89
            body += _box(80,y,800,75,"#edf2ff" if i<len(steps)-1 else "#fff1cc")
            body += _label(480,y+49,step, min(36, 750/max(1,len(str(step)))))
        return _svg(body,"分步算式")
    raise ValueError(f"unknown component {component}")
