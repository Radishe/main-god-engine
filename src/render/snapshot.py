"""P5 呈现层：帧 DTO 编译器（D26）。

把「副本声明 + 局部轴快照 + 呈现元数据」编译成可序列化、可归档的帧数据。
纯只读：不持有永久状态，不接触引擎账本，不参与结算。轴名一律来自实例
声明的数据，本模块不写死任何具体轴字面量。
"""

import copy

# 帧 DTO 只携带呈现所需字段：无账本、无结算、无 payout 任何字段。
_FRAME_KEYS = ("instance_id", "instance_type", "tick", "profile", "renderer_id",
               "view", "axis", "delta", "axes_before", "axes_after", "event",
               "scene_script")


def build_frame(instance, meta, tick, axis, delta, event):
    """编译一帧；instance 为副本声明 dict，meta 为 registry.resolve 结果。

    返回普通 dict（JSON 可序列化）。缺少必要字段时返回 None，由调用方决定
    降级，不在本模块抛引擎级异常。
    """
    if not isinstance(instance, dict) or not isinstance(meta, dict):
        return None
    iid = instance.get("instance_id")
    if not iid or axis is None:
        return None
    ev = {
        "kind": event.get("kind") if isinstance(event, dict) else None,
        "label": event.get("label") if isinstance(event, dict) else None,
    }
    frame = {
        "instance_id": iid,
        "instance_type": instance.get("instance_type"),
        "tick": tick,
        "profile": meta.get("id"),
        "renderer_id": meta.get("renderer_id"),
        "view": meta.get("view"),
        "axis": axis,
        "delta": delta,
        "axes_before": copy.deepcopy(instance.get("axes") or {}),
        "axes_after": copy.deepcopy(instance.get("axes") or {}),
        "event": ev,
        # D29: the scene script is instance data, carried into the frame so
        # scene builders read declarations instead of hardcoded axis/event names.
        "scene_script": copy.deepcopy(instance.get("scene_script")),
    }
    # 应用本 tick 的增量到 after 快照（与 loader 的单 tick 快照语义一致）。
    if axis in frame["axes_after"]:
        frame["axes_after"][axis] = frame["axes_after"][axis] + delta
    else:
        frame["axes_after"][axis] = delta
    return {k: frame[k] for k in _FRAME_KEYS}


def frame_fingerprint(frame):
    """帧的可归档指纹（稳定 JSON 的 SHA-256 由调用方计算，此处只出规范串）。"""
    import json
    return json.dumps(frame, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
