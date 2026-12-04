"""穹顶剖面场景模板（D29：数据驱动）。

只读帧里的 scene_script 声明：bindings 给出「角色 -> 轴名+上限」，
cues 给出哪些事件触发高亮。本模板只认角色名（air/level/doors/progress），
不认具体轴名、事件名或副本标题——那些都是副本数据。无合法声明时返回
None，由注册表降级到通用几何。不接触任何持久状态或结算。
"""

_SPACING = 2.2


def _number(axes, key, default):
    value = axes.get(key, default)
    return value if isinstance(value, (int, float)) else default


def _bound(script, role, axes):
    """从 bindings[role] 取 (值, 上限)；缺声明返回 None 让调用方降级。"""
    binding = (script.get("bindings") or {}).get(role)
    if not isinstance(binding, dict) or not isinstance(binding.get("axis"), str):
        return None
    ceiling = binding.get("max")
    if not isinstance(ceiling, (int, float)) or ceiling <= 0:
        return None
    return _number(axes, binding["axis"], 0), ceiling


def build(frame):
    script = frame.get("scene_script") or {}
    if script.get("kind") != "dome_scene":
        return None
    air = _bound(script, "air", frame.get("axes_after") or {})
    level = _bound(script, "level", frame.get("axes_after") or {})
    doors = _bound(script, "doors", frame.get("axes_after") or {})
    progress = _bound(script, "progress", frame.get("axes_after") or {})
    if None in (air, level, doors, progress):
        return None

    a_val, a_max = air
    lv_val, lv_max = level
    dr_val, dr_max = doors
    pg_val, pg_max = progress
    levels = int(lv_max)
    event = frame.get("event") or {}
    kind = event.get("kind") or ""
    cues = script.get("cues") or {}

    objects = []
    objects.append({"id": "dome_shell", "type": "sphere",
                    "size": [levels * 1.5, levels, levels * 1.5],
                    "position": [0, 0, 0], "color": "#2a4a6a",
                    "wireframe": True, "opacity": 0.35})

    sealed = int(dr_val)
    current = int(lv_val)
    for i in range(levels):
        y = -levels + i * _SPACING
        reached = i >= (levels - current)
        objects.append({
            "id": "deck_%d" % i, "type": "cylinder",
            "size": [4.2, 0.18, 4.2], "position": [0, y, 0],
            "color": "#3a4a5a" if reached else "#222a34", "opacity": 0.9,
        })
        objects.append({
            "id": "door_%d" % i, "type": "box",
            "size": [1.4, 1.0, 0.25], "position": [0, y + 0.7, 2.0],
            "color": "#E24B4A" if i < sealed else "#5DCAA5",
            "highlight": (kind in (cues.get("door_highlight") or [])
                          and i == levels - current),
            "label": "SEALED" if i < sealed else "OPEN",
        })

    objects.append({"id": "shaft", "type": "cylinder",
                    "size": [0.8, levels * 2, 0.8], "position": [3.2, 0, 0],
                    "color": "#7F77DD", "wireframe": True, "opacity": 0.5})

    # 水位：随 air 相对其声明上限的下降而上升
    water_ratio = max(0.0, min(1.0, (a_max - a_val) / a_max))
    water_y = -levels + water_ratio * (levels * 2 - 2)
    objects.append({"id": "water", "type": "plane",
                    "size": [levels * 3, levels * 3], "position": [0, water_y, 0],
                    "color": "#378ADD", "opacity": 0.35, "rotate_flat": True})

    airlock_open = kind == cues.get("airlock_open")
    objects.append({"id": "airlock", "type": "cylinder", "size": [1.2, 0.3, 1.2],
                    "position": [0, levels, 0],
                    "color": "#FAC775" if airlock_open else "#888780",
                    "highlight": airlock_open, "label": "AIRLOCK"})

    # 进度柱按声明上限归一（无魔数）
    bar_h = max(0.2, (pg_val / pg_max) * 4.0)
    objects.append({"id": "progress", "type": "box", "size": [0.4, bar_h, 0.4],
                    "position": [-4.2, -levels, 0], "color": "#9FE1CB", "label": "ESCAPE"})

    return {
        "kind": script["kind"],
        "title": script.get("title") or frame["instance_id"],
        "objects": objects,
        "camera": {"position": [14, 7, 18], "look_at": [0, 0, 0], "fov": 45},
        "lights": [
            {"type": "ambient", "color": "#304050", "intensity": 0.8},
            {"type": "directional", "color": "#bcd8ff", "intensity": 1.2, "position": [8, 14, 10]},
        ],
        "hud": {
            "instance_id": frame["instance_id"], "tick": frame["tick"],
            "event_kind": kind, "event_label": event.get("label"),
            "axis": frame["axis"], "delta": frame["delta"],
            "axes": frame["axes_after"],
        },
        "affects_settlement": False,
    }
