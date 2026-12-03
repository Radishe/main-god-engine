"""场景构造器：档案局夜班值守室（NIGHTWATCH07 的剧情 3D）。

按帧里的轴快照与事件绘制档案室：值守桌、名单板、按 tick 逐张钉上的便签、
证词连线、挂钟与违规戳记。画面状态由数据驱动，不写死具体 tick；
本模块只描述呈现，不接触任何持久状态或结算。
"""

_CLOSURE = "closure"
_CLUE = "clue"
_BREACH = "breach"
_TESTIMONY = "testimony"

# 事件 -> 便签在板上的锚点（呈现剧本：哪类事件贴哪张）
_NOTE_SLOTS = {
    "read_list": (-2.4, 1.6),
    "collect_clue": (-0.8, 1.6),
    "cross_examine": (0.8, 1.6),
    "false_call": (2.4, 1.6),
    "isolate": (0.0, 0.2),
    "name_replacer": (0.0, -1.2),
}


def _number(axes, key, default):
    value = axes.get(key, default)
    return value if isinstance(value, (int, float)) else default


def build(frame):
    axes = frame.get("axes_after") or {}
    before = frame.get("axes_before") or {}
    event = frame.get("event") or {}
    kind = event.get("kind") or ""
    tick = frame.get("tick") or 1
    closure = _number(axes, _CLOSURE, 0)
    breach = _number(axes, _BREACH, 0)
    clues = _number(axes, _CLUE, 0)

    objects = []
    # 值守桌
    objects.append({"id": "desk", "type": "box", "size": [9, 0.3, 4],
                    "position": [0, -0.9, 0], "color": "#6b4f35"})
    # 名单板（背板）
    objects.append({"id": "board", "type": "box", "size": [7, 4, 0.2],
                    "position": [0, 1.2, -1.6], "color": "#d9d2c4"})

    # 已触发的便签：按 tick 顺序钉到板上（current tick 高亮）
    slots = list(_NOTE_SLOTS.items())
    for index, (note_kind, (x, y)) in enumerate(slots):
        # 本帧只显示到已发生的事件：用 event_flags 由查看器叠加更精确；
        # 这里用 tick 序号近似（第 n 个槽位在第 n 个 tick 出现）。
        appeared = index < tick
        objects.append({
            "id": "note_%s" % note_kind, "type": "plane",
            "size": [1.3, 0.9], "position": [x, y, -1.45],
            "color": "#E24B4A" if note_kind == "false_call" else "#FAC775",
            "opacity": 0.95 if appeared else 0.12,
            "highlight": kind == note_kind,
            "label": note_kind,
            "text": event.get("label") if kind == note_kind else None,
        })

    # 证词连线：交叉质证/隔离时出现
    if kind in ("cross_examine", "isolate"):
        objects.append({"id": "testimony_link", "type": "line",
                        "from": [-2.4, 1.6, -1.3], "to": [0.8, 1.6, -1.3],
                        "color": "#993C1D", "label": "CONTRADICTION"})

    # 挂钟：tick 推进时指针转动（视觉用旋转角表达）
    objects.append({"id": "clock", "type": "cylinder", "size": [0.9, 0.12, 0.9],
                    "position": [-3.6, 2.8, -1.4], "color": "#444441",
                    "rotation_z": tick * 0.5, "label": "CLOCK"})

    # 违规戳记：出现违规应答时盖在名单上
    if breach > 0:
        objects.append({"id": "breach_stamp", "type": "box", "size": [1.2, 0.5, 0.1],
                        "position": [2.4, -0.4, -1.3], "color": "#E24B4A",
                        "highlight": True, "label": "BREACH"})

    # 结案进度：桌面上的封存条
    objects.append({"id": "closure_bar", "type": "box",
                    "size": [max(0.3, closure / 14.0), 0.25, 0.5],
                    "position": [-4.2, -0.6, 1.2], "color": "#9FE1CB", "label": "CLOSURE"})

    return {
        "kind": "archive_scene",
        "title": "第七夜值守名单 · 档案局夜班室",
        "objects": objects,
        "camera": {"position": [0, 3.5, 11], "look_at": [0, 0.8, -1], "fov": 42},
        "lights": [
            {"type": "ambient", "color": "#3a3030", "intensity": 0.9},
            {"type": "point", "color": "#FAC775", "intensity": 1.1, "position": [0, 4, 2]},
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
