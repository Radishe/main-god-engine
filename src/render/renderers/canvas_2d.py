"""Canvas 2D 渲染器（D26）：2D 平面与涂鸦墙共用的矢量场景描述。"""

_STYLE = {
    "flat_2d": {"background": "#f4f2ec", "ink": "#2c2c2a", "accent": "#185FA5"},
    "stylized_graffiti": {"background": "#fbf4e8", "ink": "#4A1B0C", "accent": "#D85A30"},
}


def render(frame, bars, bounds):
    pipeline = frame.get("profile") or ""
    style = _STYLE.get("stylized_graffiti" if pipeline == "graffiti" else "flat_2d",
                       _STYLE["flat_2d"])
    rects = []
    for index, bar in enumerate(bars):
        rects.append({
            "id": "axis_%d" % index,
            "label": bar["name"],
            "x": 40 + index * 130,
            "y": 300 - min(bar["height"] * 40, 220),
            "w": 90,
            "h": min(bar["height"] * 40, 220),
            "color": bar["color"],
            "highlight": bar["highlight"],
            "before": bar["before"],
            "after": bar["after"],
        })
    return {
        "mode": "canvas_2d",
        "pipeline": pipeline,
        "style": style,
        "rects": rects,
        "hud": {
            "instance_id": frame["instance_id"],
            "tick": frame["tick"],
            "event_label": frame["event"]["label"],
            "axis": frame["axis"],
            "delta": frame["delta"],
            "axes": frame["axes_after"],
        },
        "degraded": False,
        "affects_settlement": False,
    }
