"""tools/game.py — 可玩 3D 副本的本地游戏服务（D27）。

浏览器玩家做选择 -> 服务端用**真实** loader 声明 / scoring / Engine.settle
结算 -> 返回账本变化。不伪造账本、不绕过结算、不发明规则：每个选项只决定
「本局走副本声明里的哪些事件」，终态轴值由这些事件的 delta 累计得出，
completion 由剧本的结局分支决定，payout 一律由引擎按 D20 重算。

只依赖 Python 标准库。启动：
    python tools/game.py --port 8900
浏览器打开 http://127.0.0.1:8900/tools/viewer/play.html
"""
import argparse
import copy
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.core.ledger import Engine, digest
from src.core.scoring import decode_claims, compute_payout
import src.loader as loader
import src.notary as notary
import vocab as vocabulary

# 决策剧本：选项 -> (走的 tick 列表, completion, 结局文案)。
# tick 全部来自副本自己的 events，不新增事件、不发明数值。
SCRIPTS = {
    "NIGHTWATCH07": {
        "decisions": [
            {"id": "false_call", "prompt": "门外有人喊你的名字——那名字不在名单上。你怎么办？",
             "options": [
                 {"id": "ignore", "label": "不应答，继续核对名单", "ticks": [1, 2, 3, 5, 6],
                  "completion": "success", "ending": "你在名单第四行画了圈。清晨，那一行空了。"},
                 {"id": "answer", "label": "应答那个名字（违规）", "ticks": [1, 2, 3, 4],
                  "completion": "failure", "ending": "你回应了不该回应的名字。名单上的你被替换了。"},
             ]},
        ],
    },
    "DOME07": {
        "decisions": [
            {"id": "bulkhead", "prompt": "第三层进水，前方两条舱门：一条通向维修竖井，一条已经变形。",
             "options": [
                 {"id": "right", "label": "走完好的舱门，继续上升", "ticks": [1, 2, 3, 4, 5, 7],
                  "completion": "success", "ending": "气闸开启，你浮出水面。"},
                 {"id": "wrong", "label": "推开变形的舱门（走错）", "ticks": [1, 2, 3, 4, 5, 6],
                  "completion": "failure", "ending": "舱门卡死，氧气耗尽。观测站沉入黑暗。"},
             ]},
        ],
    },
}

STATE = {"engine": None, "registry": None, "runs": []}


def init_engine():
    base = json.loads((ROOT / "gates" / "fixtures" / "f3-ledger.json").read_text(encoding="utf-8"))
    hooks = SimpleHooks()
    STATE["engine"] = Engine(base, hooks=hooks)
    STATE["registry"] = vocabulary.load_all()
    STATE["runs"] = []


class SimpleHooks:
    def __init__(self):
        self.commits = []
        self.rejections = []

    def committed(self, iid, delta):
        self.commits.append((iid, delta))

    def reject(self, code, detail):
        self.rejections.append((code, detail))


def axes_after_events(instance, ticks):
    """按选中 tick 顺序累计轴 delta（游戏侧局部状态，不写账本、不改 loader）。"""
    axes = copy.deepcopy(instance.get("axes") or {})
    events = {e["tick"]: e for e in instance.get("events", [])}
    used = []
    for tick in ticks:
        ev = events.get(tick)
        if ev is None:
            continue
        axis = ev["axis"]
        axes[axis] = axes.get(axis, 0) + ev["delta"]
        used.append({"tick": tick, "kind": ev["kind"], "label": ev["label"],
                     "axis": axis, "delta": ev["delta"], "axes_after": copy.deepcopy(axes)})
    return axes, used


def play(instance_id, option_id, run_id):
    script = SCRIPTS.get(instance_id)
    if not script:
        raise ValueError("unknown_instance:" + instance_id)
    chosen = None
    for decision in script["decisions"]:
        for option in decision["options"]:
            if option["id"] == option_id:
                chosen = (decision, option)
    if chosen is None:
        raise ValueError("unknown_option:" + option_id)

    decision, option = chosen
    path = ROOT / "content" / "instances" / instance_id
    inst = loader.load(path / "instance.json")
    original = json.loads((path / "settlement.json").read_text(encoding="utf-8"))
    axes, used = axes_after_events(inst, option["ticks"])

    # 结算轴：副本声明的 volume 是理论最高分；玩家终态轴值作为 score。
    volume = inst["settlement_evidence"]["volume"]
    score = max(0, min(volume, axes.get("closure", axes.get("escape", volume))))
    completion = option["completion"]

    mf = copy.deepcopy(original)
    mf["completion"] = completion
    mf["idempotency_key"] = "%s:%s" % (run_id, instance_id)
    if completion == "success":
        claims = decode_claims(mf)
        claims["score"] = score
        claims["volume"] = volume
        mf["claims"] = json.dumps(claims, ensure_ascii=False, separators=(",", ":"))
    else:
        # failure: claims 不参与支付；引擎按 task_volume 自行扣点
        mf.pop("claims", None)

    before = STATE["engine"].ledger().as_dict()["credits"]
    sha_before = digest(STATE["engine"].ledger())
    STATE["engine"].settle(mf, registry=STATE["registry"], task_volume=volume)
    after = STATE["engine"].ledger().as_dict()["credits"]
    sha_after = digest(STATE["engine"].ledger())

    result = {
        "run_id": run_id, "instance_id": instance_id,
        "decision": decision["id"], "option": option_id,
        "ending": option["ending"], "completion": completion,
        "score": score, "volume": volume,
        "steps": used, "axes_final": axes,
        "credits_before": before, "credits_after": after,
        "delta": after - before,
        "sha_before": sha_before, "sha_after": sha_after,
    }
    STATE["runs"].append(result)
    return result


class Handler(BaseHTTPRequestHandler):
    def _json(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _static(self, rel):
        target = (ROOT / rel).resolve()
        if not str(target).startswith(str(ROOT)) or not target.is_file():
            self.send_error(404)
            return
        data = target.read_bytes()
        ctype = "text/html; charset=utf-8" if target.suffix == ".html" else \
                "text/javascript; charset=utf-8" if target.suffix == ".js" else \
                "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/state":
            self._json(200, {"credits": STATE["engine"].ledger().as_dict()["credits"],
                             "runs": STATE["runs"]})
        elif path == "/api/scripts":
            self._json(200, SCRIPTS)
        elif path.startswith("/tools/") or path.startswith("/evidence/"):
            self._static(path.lstrip("/"))
        else:
            self.send_error(404)

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/reset":
            init_engine()
            self._json(200, {"ok": True})
            return
        if path != "/api/play":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            result = play(body["instance_id"], body["option"], body.get("run-id", "PLAY"))
            self._json(200, {"ok": True, "result": result})
        except Exception as exc:
            self._json(400, {"ok": False, "error": str(exc)})

    def log_message(self, fmt, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description="Playable 3D dungeon game server")
    parser.add_argument("--port", type=int, default=8900)
    a = parser.parse_args()
    init_engine()
    print("GAME READY credits=%d http://127.0.0.1:%d/tools/viewer/play.html" % (
        STATE["engine"].ledger().as_dict()["credits"], a.port), flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
