"""未知 renderer_id 的降级视图（D26）：不崩溃、不写账本、纯文本。"""


def render(frame, bars, bounds):
    lines = [
        "%s tick=%s profile=%s renderer=fallback" % (
            frame["instance_id"], frame["tick"], frame.get("profile")),
        "event: %s (%s)" % (frame["event"]["label"], frame["event"]["kind"]),
    ]
    for bar in bars:
        lines.append("  %-14s %s -> %s  %s" % (
            bar["name"], bar["before"], bar["after"], bar["sign"]))
    return {"mode": "text_fallback", "lines": lines, "degraded": True,
            "affects_settlement": False}
