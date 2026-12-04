"""tools/game.py — 可玩 3D 副本的本地游戏服务（D27）。

浏览器玩家做选择 -> 服务端用**真实** loader 声明 / scoring / Engine.settle
结算 -> 返回账本变化。不伪造账本、不绕过结算、不发明规则：决策剧本在副本
自己的 instance.json 的 `decisions` 字段里（D28 下沉），加可玩副本 = 写 JSON、
不改本文件；每个选项只选「走副本声明里的哪些 tick」，终态轴值取该路径最后
一个 tick 的 loader 单 tick 快照（与渲染帧同语义），completion 由数据声明，
payout 一律由引擎按 D20 重算。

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

# 决策剧本不在这里硬编码——它在副本自己的 instance.json 的 `decisions` 字段里。
# 加一个可玩副本 = 写一个 JSON，不改本文件。scripts() 从磁盘只读加载。
def instance_ids():
    base = ROOT / "content" / "instances"
    return sorted(p.name for p in base.iterdir()
                  if p.is_dir() and (p / "instance.json").is_file()
                  and "decisions" in (json.loads((p / "instance.json").read_text(encoding="utf-8")) or {}))


def scripts():
    """从每个副本的 instance.json 读 decisions，供浏览器渲染决策面板。"""
    return {iid: {"decisions": json.loads(
        (ROOT / "content" / "instances" / iid / "instance.json").read_text(encoding="utf-8")
    )["decisions"]} for iid in instance_ids()}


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


def snapshots_for_ticks(instance, ticks):
    """用 loader.apply_event 取每个 tick 的单 tick 快照（与渲染帧同一语义）。

    不再在引擎外累计 delta——loader 每次从原始 axes 重算，终态 tick 的快照
    就是该副本声明的终态轴值（completion_basis 里的口径）。未声明轴/非整数
    由 loader 校验并抛错，不在本层静默补 0。
    """
    used = []
    for tick in ticks:
        axes, axis = loader.apply_event(instance, tick=tick)
        ev = next(e for e in instance.get("events", []) if e.get("tick") == tick)
        used.append({"tick": tick, "kind": ev["kind"], "label": ev["label"],
                     "axis": axis, "delta": ev["delta"], "axes_after": axes})
    return used


def play(instance_id, option_id, run_id):
    path = ROOT / "content" / "instances" / instance_id
    inst = loader.load(path / "instance.json")
    decisions = inst.get("decisions")
    if not decisions:
        raise ValueError("no_decisions:" + instance_id)
    chosen = None
    for decision in decisions:
        for option in decision["options"]:
            if option["id"] == option_id:
                chosen = (decision, option)
    if chosen is None:
        raise ValueError("unknown_option:" + option_id)

    decision, option = chosen
    original = json.loads((path / "settlement.json").read_text(encoding="utf-8"))
    used = snapshots_for_ticks(inst, option["ticks"])

    # 终态轴值 = 本路径最后一个 tick 的单 tick 快照（不是累计）；
    # 结算轴名由副本声明的 score_axis 给出——本层不写死任何轴名字面量。
    volume = inst["settlement_evidence"]["volume"]
    score_axis = decision["score_axis"]
    final_axes = used[-1]["axes_after"] if used else (inst.get("axes") or {})
    score = max(0, min(volume, final_axes.get(score_axis, 0)))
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
        "steps": used, "axes_final": final_axes,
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
            self._json(200, scripts())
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
