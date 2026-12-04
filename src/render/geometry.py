"""P5 呈现层：程序化场景几何（D26）。

把帧 DTO 的轴快照映射成渲染器可消费的场景图元。轴名来自数据，本模块
不写死任何具体轴字面量；同一套几何被 3D / 2D 渲染器共享。
"""

# 视觉编码：每个轴一个柱体，高度按该轴数值相对基准缩放；事件轴高亮。
_BASE_HEIGHT = 1.0
_UNIT = 0.06
_CAP = 12.0
_PALETTE = ("#7F77DD", "#1D9E75", "#D85A30", "#BA7517", "#378ADD", "#993556")


def axis_color(index):
    """按稳定顺序取色；不依赖轴名语义。"""
    return _PALETTE[index % len(_PALETTE)]


def bar_height(value):
    """把任意整数轴值映射成有界的正高度。"""
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = 0.0
    return round(_BASE_HEIGHT + min(abs(number) * _UNIT, _CAP), 3)


def scene_from_frame(frame):
    """从帧构造场景图元列表：每轴一个 bar，含 before/after 与高亮标记。"""
    if not frame:
        return []
    before = frame.get("axes_before") or {}
    after = frame.get("axes_after") or {}
    names = list(after.keys()) or list(before.keys())
    bars = []
    for index, name in enumerate(names):
        b = before.get(name, 0)
        a = after.get(name, b)
        bars.append({
            "name": name,
            "before": b,
            "after": a,
            "height": bar_height(a),
            "color": axis_color(index),
            "highlight": name == frame.get("axis"),
            "sign": "up" if (a - b) > 0 else ("down" if (a - b) < 0 else "flat"),
        })
    return bars


def scene_bounds(bars):
    """给 3D 相机用的场景包围盒（按柱数等距排布）。"""
    count = max(len(bars), 1)
    return {"width": round(count * 1.8, 2), "scene_depth": 2.4,
            "max_height": round(_BASE_HEIGHT + _CAP, 2)}
