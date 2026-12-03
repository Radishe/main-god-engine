"""three.js WebGL 渲染器（D26）：输出真 3D 场景描述供浏览器绘制。

场景含程序化 mesh（柱体）、透视相机、方向光与事件标签；全部由图元数据
驱动。本模块只产出视图 JSON，不渲染像素、不接触账本、不导入引擎模块。
"""


def render(frame, bars, bounds):
    camera = {
        "type": "perspective",
        "fov": 45,
        "position": [bounds["width"] * 0.9 + 3, 5.5, 8],
        "look_at": [bounds["width"] * 0.45, 1.5, 0],
    }
    lights = [
        {"type": "ambient", "color": "#404050", "intensity": 0.6},
        {"type": "directional", "color": "#ffffff", "intensity": 1.1,
         "position": [5, 10, 7]},
    ]
    meshes = []
    for index, bar in enumerate(bars):
        h = bar["height"]
        meshes.append({
            "id": "axis_%d" % index,
            "label": bar["name"],
            "type": "box",
            "size": [1.0, h, 1.0],
            "position": [index * 1.8, h / 2.0, 0],
            "color": bar["color"],
            "highlight": bar["highlight"],
            "before": bar["before"],
            "after": bar["after"],
            "sign": bar["sign"],
        })
    ground = {
        "id": "ground",
        "type": "plane",
        "size": [bounds["width"] + 4, bounds["depth"] + 3],
        "color": "#1a1a22",
    }
    return {
        "mode": "webgl_mesh",
        "camera": camera,
        "lights": lights,
        "meshes": meshes,
        "ground": ground,
        "hud": {
            "instance_id": frame["instance_id"],
            "tick": frame["tick"],
            "event_kind": frame["event"]["kind"],
            "event_label": frame["event"]["label"],
            "axis": frame["axis"],
            "delta": frame["delta"],
            "axes": frame["axes_after"],
        },
        "degraded": False,
        "affects_settlement": False,
    }
