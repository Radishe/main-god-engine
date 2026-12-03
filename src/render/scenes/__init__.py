"""剧情场景剧本注册表（D26 场景化真 3D）。

按副本声明的 instance_type 选择场景构造器；未注册的类型返回 None，
由渲染器降级到通用视图。场景构造器只消费帧数据，不接触持久状态。
"""

from . import dome, archive

_BUILDERS = {
    "spatial_survival_puzzle": dome.build,
    "rule_horror_deduction": archive.build,
}


def build_scene(frame):
    """按副本类型构造剧情场景；无匹配剧本时返回 None。"""
    if not frame:
        return None
    builder = _BUILDERS.get(frame.get("instance_type"))
    return builder(frame) if builder else None


def registered_types():
    return tuple(_BUILDERS.keys())
