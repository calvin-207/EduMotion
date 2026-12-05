"""Exact SVG models for arithmetic, geometry, measurement, and data lessons."""
from math import cos, sin, radians, acos, degrees, ceil
from decimal import Decimal
import re
from .math_visuals import _svg, _label, _box, _integer


def _line(x1, y1, x2, y2, color="#245bc2", dash=""):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="4" stroke-linecap="round" {dash}/>'


def _dot(x, y, r=6, color="#245bc2"):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>'


def _grid(cols, rows, x, y, w, h):
    body = _box(x, y, w, h, "#e8f1ff", "#245bc2")
    for i in range(1, cols):
        body += _line(x+i*w/cols, y, x+i*w/cols, y+h, "#afc6eb")
    for i in range(1, rows):
        body += _line(x, y+i*h/rows, x+w, y+i*h/rows, "#afc6eb")
    return body


def _decimal(value):
    raw = str(value)
    if not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,4})?", raw):
        raise ValueError("expected a nonnegative decimal with at most four fractional digits")
    return Decimal(raw)


def _decimal_cells(value, scale):
    return f"{value:.{scale}f}"


def _right(x, y, value, size=32, color="#24334b"):
    return _label(x,y,value,size,color).replace("<text ", '<text text-anchor="end" font-family="monospace" ', 1)


def _point(cx,cy,r,theta):
    return cx+r*cos(radians(theta)), cy-r*sin(radians(theta))


def render_topic_visual(component, props):
    if component == "Protractor":
        angle=_integer(props["degrees"])
        stage=props.get("stage",3)
        if not 0<=angle<=180 or stage not in (1,2,3):
            raise ValueError("invalid protractor")
        cx,cy,r=480,240,208
        body=f'<path d="M{cx-r} {cy} A{r} {r} 0 0 1 {cx+r} {cy} Z" fill="#edf2ff" stroke="#245bc2" stroke-width="3"/>'
        for theta in range(0,181,5):
            x1,y1=_point(cx,cy,r,theta)
            x2,y2=_point(cx,cy,r-(17 if theta%10==0 else 8),theta)
            body+=_line(x1,y1,x2,y2,"#52647c")
            if theta%30==0:
                x,y=_point(cx,cy,r-34,theta)
                body+=_label(x,y+5,180-theta,17)
                x,y=_point(cx,cy,r-61,theta)
                body+=_label(x,y+5,theta,17,"#925400")
        body+=_dot(cx,cy,8,"#d99a27")
        if stage>=2:
            body+=_line(cx,cy,cx+r,cy,"#d99a27")
        if stage>=3:
            x,y=_point(cx,cy,r-8,angle)
            body+=_line(cx,cy,x,y,"#d99a27")
        body+=_label(480,285,["中心对准顶点","起始边对准0°","从起始边的0°读："+str(angle)+"°"][stage-1],28)
        return _svg(body,"双向刻度量角器")
    if component == "TriangleAngleSum":
        angles=[_integer(v) for v in props["angles"]]
        if len(angles)!=3 or any(v<=0 for v in angles) or sum(angles)!=180:
            raise ValueError("three positive angles must sum to 180")
        cx,cy,r=480,230,185
        start=0
        body=""
        colors=["#bad4fd","#ffd98d","#b9e2d0"]
        for angle,color in zip(angles,colors):
            end=start+angle
            x1,y1=_point(cx,cy,r,start)
            x2,y2=_point(cx,cy,r,end)
            body+=f'<path d="M{cx} {cy} L{x1} {y1} A{r} {r} 0 0 0 {x2} {y2} Z" fill="{color}" stroke="#40526c" stroke-width="3"/>'
            x,y=_point(cx,cy,r*.72,(start+end)/2)
            body+=_label(x,y+8,f"{angle}°",25)
            start=end
        body+=_label(480,282," + ".join(f"{v}°" for v in angles)+" = 180°",30)
        return _svg(body,"三个角拼成平角")
    if component == "DecimalPlace":
        raw=str(props["number"])
        _decimal(raw)
        integer,fraction=raw.split(".") if "." in raw else (raw,"")
        labels=list(reversed(["个位","十位","百位","千位","万位","十万位"][:len(integer)]))+["小数点"]+["十分位","百分位","千分位","万分位"][:len(fraction)]
        digits=list(integer)+["."]+list(fraction)
        cell=min(115,880/len(digits))
        left=480-len(digits)*cell/2
        body=""
        for i,(digit,label) in enumerate(zip(digits,labels)):
            x=left+i*cell
            body+=_box(x+3,60,cell-6,145,"#fff1cc" if label==props.get("focus") else "#edf2ff")
            body+=_label(x+cell/2,103,label,min(24,cell/3.3))
            body+=_label(x+cell/2,170,digit,46,"#245bc2")
        body+=_label(480,268,"小数点右边依次是十分位、百分位……",28)
        return _svg(body,"小数数位")
    if component == "DecimalCompare":
        a,b=(_decimal(props[key]) for key in ("left","right"))
        scale=max(1,-a.as_tuple().exponent,-b.as_tuple().exponent)
        sa,sb=(_decimal_cells(v,scale) for v in (a,b))
        relation=">" if a>b else "<" if a<b else "="
        body=_right(600,90,sa,58)+_right(600,165,sb,58)
        body+=_label(480,268,f"{sa} {relation} {sb}",46,"#925400")
        return _svg(body,"对齐数位比较小数")
    if component == "DecimalArithmetic":
        a,b=(_decimal(props[key]) for key in ("a","b"))
        op=props["op"]
        if op not in ("+","-") or (op=="-" and a<b):
            raise ValueError("invalid elementary decimal arithmetic")
        result=a+b if op=="+" else a-b
        scale=max(1,-a.as_tuple().exponent,-b.as_tuple().exponent)
        body=_right(650,65,_decimal_cells(a,scale),42)+_right(650,125,_decimal_cells(b,scale),42)
        body+=_label(275,125,op,44)+_line(260,140,680,140)
        if props.get("stage",2)>=2:
            body+=_right(650,205,_decimal_cells(result,scale),42,"#925400")
        body+=_label(480,270,"小数点对齐，相同数位相加减",28)
        return _svg(body,"小数加减法")

    if component == "AreaModel":
        length, width = (_integer(props[key]) for key in ("length","width"))
        unit = props.get("unit", "米")
        if unit not in ("米", "千米", "厘米", "分米", "格") or not length or not width:
            raise ValueError("invalid rectangle")
        scale = min(600/length, 180/width)
        w,h=length*scale,width*scale
        x,y=480-w/2,135-h/2
        split_at = props.get("split_at")
        if split_at is not None:
            split_at = _integer(split_at)
            if not 0 < split_at < length:
                raise ValueError("split_at must be inside the rectangle length")
            left_width = w * split_at / length
            right_width = w - left_width
            body = (
                f'<g class="area-part area-part-left"><rect x="{x}" y="{y}" width="{left_width}" height="{h}" rx="3" fill="#b9d2fc" stroke="#245bc2" stroke-width="3"/></g>'
                f'<g class="area-part area-part-right"><rect x="{x+left_width}" y="{y}" width="{right_width}" height="{h}" rx="3" fill="#ffe1a6" stroke="#c68c2d" stroke-width="3"/></g>'
                + _line(x+left_width,y,x+left_width,y+h,"#925400")
            )
        else:
            body = _grid(min(length,10),min(width,10),x,y,w,h) if props.get("show_grid") and length<=10 and width<=10 else _box(x,y,w,h,"#dceaff","#245bc2")
        body += _label(480,y-10,f"{length}{unit}",25)
        body += _label(x-65,135,f"{width}{unit}",24)
        area_unit = "平方"+unit if unit!="格" else "格"
        body += _label(480,280,f"{length} × {width} = {length*width}{area_unit}",34)
        return _svg(body,"长方形面积模型")
    if component == "ArithmeticLongMultiplication":
        a,b=(_integer(props[key]) for key in ("a","b"))
        if not 1<=a<=9999 or not 1<=b<=99:
            raise ValueError("multiplication supports up to four by two digits")
        digits=list(reversed(str(b)))
        rows=[a*int(d)*10**i for i,d in enumerate(digits)]
        stage=props.get("stage",len(rows)+1)
        body=_right(665,36,a,32)+_right(665,72,b,32)+_label(445,72,"×",32)
        body+=_line(430,83,710,83)
        for i,partial in enumerate(rows[:stage]):
            body+=_right(665,119+40*i,partial,32,"#245bc2")
            body+=_label(805,119+40*i,f"乘{int(digits[i])*10**i}",23)
        if stage>len(rows):
            body+=_line(430,174,710,174)+_right(665,218,a*b,32,"#925400")
        body+=_label(480,276,"每一行都是对应数位上的部分积",26)
        return _svg(body,"乘法部分积")
    if component == "ArithmeticLongDivision":
        a,b=(_integer(props[key]) for key in ("a","b"))
        if b==0:
            raise ValueError("divisor must be positive")
        q,r=divmod(a,b)
        body=_label(480,70,f"{a} ÷ {b}",52)
        body+=_box(90,100,780,68)+_label(480,145,f"{b} × {q} = {b*q}",35,"#245bc2")
        body+=_box(90,183,780,68,"#fff1cc")+_label(480,229,f"商 {q}    余数 {r}",36,"#925400")
        return _svg(body,"除法试商与验算")
    if component == "GeometryLine":
        kind=props["kind"]
        if kind not in ("segment","ray","line"):
            raise ValueError("unknown line kind")
        body=_line(150,130,810,130)
        if kind in ("segment","ray"):
            body+=_dot(150,130)+_label(150,182,"A")
        else:
            body+=_line(150,130,180,110)+_line(150,130,180,150)
        if kind=="segment":
            body+=_dot(810,130)+_label(810,182,"B")
        else:
            body+=_line(810,130,780,110)+_line(810,130,780,150)
        body+=_label(480,255,{"segment":"线段：两个端点","ray":"射线：一个端点，向一方无限延伸","line":"直线：没有端点，向两方无限延伸"}[kind],30)
        return _svg(body,"线的类型")
    if component == "Angle":
        angle=_integer(props["degrees"])
        if angle>360:
            raise ValueError("angle outside one turn")
        cx,cy,r=480,150,115
        endx=cx+r*cos(radians(angle))
        endy=cy-r*sin(radians(angle))
        body=_line(cx,cy,cx+r,cy)+_line(cx,cy,endx,endy,"#d99a27")+_dot(cx,cy)
        radius=55
        if angle==360:
            body+=f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="#d99a27" stroke-width="5"/>'
        elif angle>0:
            ex=cx+radius*cos(radians(angle))
            ey=cy-radius*sin(radians(angle))
            body+=f'<path d="M{cx+radius} {cy} A{radius} {radius} 0 {int(angle>180)} 0 {ex} {ey}" fill="none" stroke="#d99a27" stroke-width="5"/>'
        body+=_label(700,55,f"{angle}°",44,"#925400")
        body+=_label(480,285,"角的大小取决于两条边张开的程度",26)
        return _svg(body,"角度")
    if component == "ParallelLines":
        kind=props["kind"]
        if kind=="parallel":
            body=_line(160,90,800,90)+_line(160,205,800,205)
            body+=_label(480,265,"同一平面内，两条平行直线不相交",28)
        elif kind=="perpendicular":
            body=_line(180,155,780,155)+_line(480,20,480,270)
            body+='<path d="M480 115 H520 V155" fill="none" stroke="#d99a27" stroke-width="4"/>'
            body+=_label(650,105,"90°",35)
        elif kind in ("parallelogram","trapezoid"):
            points="300,45 650,45 760,230 410,230" if kind=="parallelogram" else "330,45 630,45 750,230 210,230"
            body=f'<polygon points="{points}" fill="#e8f1ff" stroke="#245bc2" stroke-width="5"/>'
            body+=_label(480,280,"两组对边分别平行" if kind=="parallelogram" else "只有一组对边平行",28)
        else:
            raise ValueError("unknown line relation")
        return _svg(body,"平行与垂直")
    if component == "Triangle":
        sides=[_integer(v) for v in props["sides"]]
        if len(sides)!=3 or not all(sides):
            raise ValueError("three positive side lengths required")
        a,b,c=sides
        if max(sides)*2>=sum(sides):
            body=_label(480,55,f"{a} + {b} + {c}",35)
            for i,s in enumerate(sides):
                body+=_line(150,95+i*47,150+620*s/max(sides),95+i*47)
                body+=_label(100,105+i*47,s,25)
            body+=_label(480,280,"较短两边之和不大于最长边，不能围成三角形",27,"#925400")
            return _svg(body,"无法构成三角形")
        vx=(a*a+c*c-b*b)/(2*a)
        vy=(c*c-vx*vx)**.5
        scale=min(620/(max(a,vx)-min(0,vx)),190/vy)
        x=480-(max(a,vx)+min(0,vx))*scale/2
        y=230
        pts=[(x,y),(x+a*scale,y),(x+vx*scale,y-vy*scale)]
        points=" ".join(f"{px},{py}" for px,py in pts)
        body=f'<polygon points="{points}" fill="#e8f1ff" stroke="#245bc2" stroke-width="5"/>'
        if props.get("angles"):
            ang=[degrees(acos((a*a+c*c-b*b)/(2*a*c))),degrees(acos((a*a+b*b-c*c)/(2*a*b))),0]
            ang[2]=180-ang[0]-ang[1]
            for (px,py),theta in zip(pts,ang):
                body+=_label(px,py-10,f"{theta:.1f}°".replace(".0°","°"),24,"#925400")
            body+=_label(480,280,"三个内角的和 = 180°",32)
        else:
            body+=_label(480,280,f"三条边：{a}、{b}、{c}",30)
        return _svg(body,"三角形")
    if component in ("BarChart","MeanModel"):
        values=[_integer(v) for v in props["values"]]
        labels=props.get("labels",[str(i+1) for i in range(len(values))])
        if not 2<=len(values)<=6 or len(labels)!=len(values) or max(values)==0:
            raise ValueError("invalid data")
        maxval=max(values)
        tick=max(1,ceil(maxval/5))
        axismax=tick*ceil(maxval/tick)
        scale=170/axismax
        body=_line(95,230,870,230,"#52647c")+_line(95,30,95,230,"#52647c")
        for value in range(0,axismax+1,tick):
            y=230-value*scale
            body+=_line(95,y,870,y,"#d7e0ee")
            body+=_label(65,y+6,value,18)
        width=730/len(values)
        for i,(value,label) in enumerate(zip(values,labels)):
            x=120+i*width
            body+=_box(x,230-value*scale,width*.65,value*scale,"#b9d2fc","#245bc2").replace("<rect ", '<rect class="bar" ', 1)
            body+=_label(x+width*.325,220-value*scale,value,25)
            body+=_label(x+width*.325,267,label,25)
        if component=="MeanModel":
            mean=sum(values)/len(values)
            y=230-mean*scale
            body+=_line(95,y,870,y,"#d99a27",'stroke-dasharray="9 6"')
            body+=_label(780,max(25,y-10),f"平均 {mean:g}",24,"#925400")
        else:
            body+=_label(480,24,props.get("unit","数量"),22)
        return _svg(body,"统计图")
    if component=="DecimalGrid":
        hundredths=_integer(props["hundredths"])
        if hundredths>100:
            raise ValueError("decimal grid supports 0 to 1")
        body=""
        for i in range(100):
            x,y=105+i%10*22,25+i//10*22
            body+=_box(x,y,20,20,"#3776d8" if i<hundredths else "#edf2ff","#c6d3ed")
        body+=_label(620,105,f"{hundredths}/100",54,"#245bc2")
        body+=_label(620,185,f"{hundredths/100:g}",64,"#925400")
        body+=_label(480,284,"整个正方形代表1，每小格是0.01",28)
        return _svg(body,"百分格小数")
    if component=="UnitConversion":
        left,right=props["left"],props["right"]
        body=_box(70,75,340,150)+_label(240,165,left,38)
        body+=_label(480,165,"=",44)
        body+=_box(550,75,340,150,"#fff1cc")+_label(720,165,right,38)
        return _svg(body,"单位换算")
    if component=="FlowDiagram":
        lanes=props["lanes"]
        if not 1<=len(lanes)<=3 or any(len(lane)>4 for lane in lanes):
            raise ValueError("invalid flow")
        total=max(sum(item[1] for item in lane) for lane in lanes)
        if total<=0:
            raise ValueError("invalid duration")
        body=""
        for i,lane in enumerate(lanes):
            x,y=85,30+i*76
            for label,duration in lane:
                if duration<=0:
                    raise ValueError("duration must be positive")
                width=790*duration/total
                body+=_box(x,y,width-4,57)+_label(x+width/2,y+37,label,min(26,width/max(len(label),1)))
                x+=width
        body+=_label(480,285,f"总用时：{total}分钟（按所示安排）",28)
        return _svg(body,"时间安排")
    if component=="BalanceModel":
        heads,legs=(_integer(props[key]) for key in ("heads","legs"))
        if not 2*heads<=legs<=4*heads or legs%2:
            raise ValueError("inconsistent heads/legs")
        rabbits=(legs-2*heads)//2
        body=_label(480,55,f"{heads}个头，{legs}条腿",38)
        body+=_box(80,80,800,65)+_label(480,122,f"全按鸡算：{heads} × 2 = {2*heads}条腿",30)
        body+=_box(80,155,800,65,"#fff1cc")+_label(480,197,f"多出的腿：{legs-2*heads} ÷ 2 = {rabbits}只兔",30)
        body+=_label(480,278,f"鸡 {heads-rabbits}只，兔 {rabbits}只",35)
        return _svg(body,"鸡兔同笼假设模型")
    raise ValueError(f"unknown topic component {component}")
