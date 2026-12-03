"""场景构造器：海底穹顶空间解谜（DOME07 的剧情 3D）。

按帧里的轴快照与事件绘制穹顶剖面：七层甲板、舱门、进水水位、维修竖井、
水面气闸。画面状态由数据驱动，不写死具体 tick；本模块只描述呈现，
不接触任何持久状态或结算。
"""

# 呈现剧本：轴名 -> 视觉语义（呈现层理解轴语义是合法的；引擎核心不读）
_AIR = "oxygen"
_DEPTH = "depth"
_DOORS = "bulkheads"
_PROGRESS = "escape"

_LEVELS = 7
_SPACING = 2.2


def _number(axes, key, default):
    value = axes.get(key, default)
    return value if isinstance(value, (int, float)) else default


def _door_states(axes):
    """按隔舱轴值决定每层门是开(通道)还是关(封舱)。"""
    sealed = int(_number(axes, _DOORS, 0))
    return [i < sealed for i in range(_LEVELS)]


def build(frame):
    axes = frame.get("axes_after") or {}
    event = frame.get("event") or {}
    kind = event.get("kind") or ""
    air = _number(axes, _AIR, 100)
    level = _number(axes, _DEPTH, _LEVELS)
    progress = _number(axes, _PROGRESS, 0)
    doors = _door_states(axes)

    objects = []
    # 穹顶外壳：半球线框（用球体的上半球近似）
    objects.append({"id": "dome_shell", "type": "sphere", "size": [_LEVELS * 1.5, _LEVELS, _LEVELS * 1.5],
                    "position": [0, 0, 0], "color": "#2a4a6a", "wireframe": True, "opacity": 0.35})

    # 七层甲板 + 舱门：按深度自下而上
    for i in range(_LEVELS):
        y = -_LEVELS + i * _SPACING
        reached = i >= (_LEVELS - level)
        objects.append({
            "id": "deck_%d" % i, "type": "cylinder",
            "size": [4.2, 0.18, 4.2], "position": [0, y, 0],
            "color": "#3a4a5a" if reached else "#222a34", "opacity": 0.9,
        })
        objects.append({
            "id": "door_%d" % i, "type": "box",
            "size": [1.4, 1.0, 0.25],
            "position": [0, y + 0.7, 2.0],
            "color": "#E24B4A" if doors[i] else "#5DCAA5",
            "highlight": (kind in ("flood_level3", "reroute", "wrong_turn") and i == _LEVELS - level),
            "label": "SEALED" if doors[i] else "OPEN",
        })

    # 维修竖井：中心圆柱
    objects.append({"id": "shaft", "type": "cylinder", "size": [0.8, _LEVELS * 2, 0.8],
                    "position": [3.2, 0, 0], "color": "#7F77DD", "wireframe": True, "opacity": 0.5})

    # 进水水位：随氧气下降而上升（可视化物理压力）
    water_ratio = max(0.0, min(1.0, (100 - air) / 100.0))
    water_y = -_LEVELS + water_ratio * (_LEVELS * 2 - 2)
    objects.append({"id": "water", "type": "plane",
                    "size": [_LEVELS * 3, _LEVELS * 3], "position": [0, water_y, 0],
                    "color": "#378ADD", "opacity": 0.35, "rotate_flat": True})

    # 水面气闸：穹顶顶端
    objects.append({"id": "airlock", "type": "cylinder", "size": [1.2, 0.3, 1.2],
                    "position": [0, _LEVELS, 0],
                    "color": "#FAC775" if kind == "surface_airlock" else "#888780",
                    "highlight": kind == "surface_airlock", "label": "AIRLOCK"})

    # 脱险进度：侧边指示柱
    objects.append({"id": "progress", "type": "box",
                    "size": [0.4, max(0.2, progress / 4.0), 0.4],
                    "position": [-4.2, -_LEVELS, 0], "color": "#9FE1CB", "label": "ESCAPE"})

    return {
        "kind": "dome_scene",
        "title": "穹顶七层 · 海下观测站剖面",
        "objects": objects,
        "camera": {"position": [14, 7, 18], "look_at": [0, 0, 0], "fov": 45},
        "lights": [
            {"type": "ambient", "color": "#304050", "intensity": 0.8},
            {"type": "directional", "color": "#bcd8ff", "intensity": 1.2, "position": [8, 14, 10]},
        ],
        "hud": {
            "instance_id": frame["instance_id"],
            "tick": frame["tick"],
            "event_kind": kind,
            "event_label": event.get("label"),
            "axis": frame["axis"],
            "delta": frame["delta"],
            "axes": frame["axes_after"],
        },
        "affects_settlement": False,
    }
