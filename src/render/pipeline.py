"""P5 呈现管线（D26）：把帧 DTO 编译成视图场景。

只读帧消费者：不持有永久状态，不调用引擎入口，不触碰任何持久化状态。
render_profile 经注册表选定 renderer_id，仅此而已；切换管线不改变结算。
"""

from . import geometry
from .renderers import render_scene, available
from .snapshot import build_frame


def compile_frame(instance, meta, tick, axis, delta, event):
    """一帧的完整编译：FrameDTO -> 场景图元 -> 视图场景 JSON。"""
    frame = build_frame(instance, meta, tick, axis, delta, event)
    if frame is None:
        return None
    bars = geometry.scene_from_frame(frame)
    bounds = geometry.scene_bounds(bars)
    scene = render_scene(frame.get("renderer_id"), frame, bars, bounds)
    return {"frame": frame, "scene": scene}


def renderers():
    return available()
