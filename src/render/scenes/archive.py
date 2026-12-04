"""档案室夜班场景模板（D29：数据驱动）。

只读帧里的 scene_script：bindings 给出角色->轴名+上限，notes 给出事件
kind->锚点坐标，note_alarm 指出告警便签，cues.testimony_line 给出触发
证词连线的事件。本模板不认具体轴名/事件名/副本标题——都是副本数据。
无合法声明返回 None，由注册表降级。不接触持久状态或结算。
"""


def _number(axes, key, default):
    value = axes.get(key, default)
    return value if isinstance(value, (int, float)) else default


def _bound(script, role, axes):
    binding = (script.get("bindings") or {}).get(role)
    if not isinstance(binding, dict) or not isinstance(binding.get("axis"), str):
        return None
    ceiling = binding.get("max")
    if not isinstance(ceiling, (int, float)) or ceiling <= 0:
        return None
    return _number(axes, binding["axis"], 0), ceiling


def build(frame):
    script = frame.get("scene_script") or {}
    if script.get("kind") != "archive_scene":
        return None
    axes = frame.get("axes_after") or {}
    progress = _bound(script, "progress", axes)
    alarm = _bound(script, "alarm", axes)
    if progress is None or alarm is None:
        return None
    p_val, p_max = progress
    a_val, _ = alarm

    event = frame.get("event") or {}
    kind = event.get("kind") or ""
    notes = script.get("notes") or {}
    alarm = script.get("note_alarm")
    cues = script.get("cues") or {}

    objects = [
        {"id": "desk", "type": "box", "size": [9, 0.3, 4],
         "position": [0, -0.9, 0], "color": "#6b4f35"},
        {"id": "board", "type": "box", "size": [7, 4, 0.2],
         "position": [0, 1.2, -1.6], "color": "#d9d2c4"},
    ]

    # 便签锚点全部来自数据；当前事件的便签高亮并显示 label。
    # 不假装历史进度（单 tick 快照不含历史），只诚实呈现「本帧发生了什么」。
    for note_kind, anchor in notes.items():
        if not isinstance(anchor, (list, tuple)) or len(anchor) != 2:
            continue
        objects.append({
            "id": "note_%s" % note_kind, "type": "plane",
            "size": [1.3, 0.9], "position": [anchor[0], anchor[1], -1.45],
            "color": "#E24B4A" if note_kind == alarm else "#FAC775",
            "highlight": kind == note_kind,
            "label": note_kind,
            "text": event.get("label") if kind == note_kind else None,
        })

    if kind in (cues.get("testimony_line") or []):
        objects.append({"id": "testimony_link", "type": "line",
                        "from": [-2.4, 1.6, -1.3], "to": [0.8, 1.6, -1.3],
                        "color": "#993C1D", "label": "CONTRADICTION"})

    objects.append({"id": "clock", "type": "cylinder", "size": [0.9, 0.12, 0.9],
                    "position": [-3.6, 2.8, -1.4], "color": "#444441",
                    "rotation_z": frame["tick"] * 0.5, "label": "CLOCK"})

    if a_val > 0:
        objects.append({"id": "breach_stamp", "type": "box", "size": [1.2, 0.5, 0.1],
                        "position": [2.4, -0.4, -1.3], "color": "#E24B4A",
                        "highlight": True, "label": "BREACH"})

    bar_h = max(0.3, (p_val / p_max) * 14.0)
    objects.append({"id": "closure_bar", "type": "box", "size": [bar_h, 0.25, 0.5],
                    "position": [-4.2, -0.6, 1.2], "color": "#9FE1CB", "label": "CLOSURE"})

    return {
        "kind": script["kind"],
        "title": script.get("title") or frame["instance_id"],
        "objects": objects,
        "camera": {"position": [0, 3.5, 11], "look_at": [0, 0.8, -1], "fov": 42},
        "lights": [
            {"type": "ambient", "color": "#3a3030", "intensity": 0.9},
            {"type": "point", "color": "#FAC775", "intensity": 1.1, "position": [0, 4, 2]},
        ],
        "hud": {
            "instance_id": frame["instance_id"], "tick": frame["tick"],
            "event_kind": kind, "event_label": event.get("label"),
            "axis": frame["axis"], "delta": frame["delta"],
            "axes": frame["axes_after"],
        },
        "affects_settlement": False,
    }
