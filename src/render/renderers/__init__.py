"""P5 渲染器实现包（D26）。

每个渲染器只消费帧 DTO 与场景图元，输出视图数据；不导入引擎模块，
不写任何持久状态。renderer_id 由 config/p5/profiles.json 注册。
"""

from . import threejs_webgl, canvas_2d, text_fallback

_RENDERERS = {
    "threejs_webgl": threejs_webgl.render,
    "canvas_2d": canvas_2d.render,
    "text_fallback": text_fallback.render,
}


def available():
    return tuple(_RENDERERS.keys())


def render_scene(renderer_id, frame, bars, bounds):
    fn = _RENDERERS.get(renderer_id)
    if fn is None:
        fn = text_fallback.render
    return fn(frame, bars, bounds)
