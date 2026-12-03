"""three.js WebGL 渲染器（D26 场景化）：输出剧情 3D 场景供浏览器绘制。

优先按副本类型构造剧情场景（穹顶剖面 / 档案室），无剧本时降级为通用
几何。本模块只产出视图 JSON，不渲染像素、不接触持久状态。
"""

from ..scenes import build_scene


def render(frame, bars, bounds):
    scene = build_scene(frame)
    if scene is not None:
        return scene

    # 降级：通用几何（无注册剧本的副本类型）
    camera = {
        "type": "perspective", "fov": 45,
        "position": [bounds["width"] * 0.9 + 3, 5.5, 8],
        "look_at": [bounds["width"] * 0.45, 1.5, 0],
    }
    objects = []
    for index, bar in enumerate(bars):
        h = bar["height"]
        objects.append({
            "id": "axis_%d" % index, "type": "box", "label": bar["name"],
            "size": [1.0, h, 1.0], "position": [index * 1.8, h / 2.0, 0],
            "color": bar["color"], "highlight": bar["highlight"],
        })
    return {
        "kind": "generic_scene", "title": "通用轴场景",
        "objects": objects, "camera": camera,
        "lights": [
            {"type": "ambient", "color": "#404050", "intensity": 0.8},
            {"type": "directional", "color": "#ffffff", "intensity": 1.1, "position": [5, 10, 7]},
        ],
        "hud": {
            "instance_id": frame["instance_id"], "tick": frame["tick"],
            "event_kind": frame["event"]["kind"], "event_label": frame["event"]["label"],
            "axis": frame["axis"], "delta": frame["delta"], "axes": frame["axes_after"],
        },
        "degraded": True, "affects_settlement": False,
    }
