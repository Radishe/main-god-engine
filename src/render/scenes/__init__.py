"""剧情场景模板注册表（D29：数据驱动）。

按 frame 里的 scene_script.kind 选模板；kind 来自副本 instance.json 的声明，
不是 instance_type 硬编码映射。加一种新副本 = 写 JSON；只有新增一种
「场景呈现类型」才需要在这里注册模板（实现层，合理）。

无 scene_script 或未注册 kind 时返回 None，由渲染器降级到通用几何。
场景构造器只消费帧数据，不接触持久状态。
"""

from . import dome, archive

# kind -> 模板实现（Python 实现层注册表；键是呈现模板类型，不是副本 ID/类型）
_TEMPLATES = {
    "dome_scene": dome.build,
    "archive_scene": archive.build,
}


def build_scene(frame):
    """按副本声明的 scene_script.kind 构造场景；无合法声明返回 None。"""
    script = frame.get("scene_script") if isinstance(frame, dict) else None
    if not isinstance(script, dict):
        return None
    template = _TEMPLATES.get(script.get("kind"))
    return template(frame) if template else None


def registered_kinds():
    return tuple(_TEMPLATES.keys())
