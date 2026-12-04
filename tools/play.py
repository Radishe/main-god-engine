"""tools/play.py — 无限流运行时入口（D17: render_profile 仅元数据占位）。

一条命令把真实副本串过主神全链：
    loader.load -> notary.admit -> loader.apply_event -> validate.py -> Engine.settle

真实组件，无 fake 替身。账本唯一写入点是 Engine.settle()。呈现层只读快照，
不写账本（I6）。用法：
    python tools/play.py                       # 默认跑 NIGHTWATCH07 + DOME07
    python tools/play.py --instances DOME07 --tick 7 --run-id DEMO-001
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.core.ledger import Engine, Rejected, digest
from src.core.scoring import compute_payout, decode_claims
import src.loader as loader
import src.notary as notary
import src.render as render
import vocab as vocabulary


class RuntimeFailure(Exception):
    """携带机器可读错误码；由 main 捕获成单行 PLAY RESULT FAIL。"""


# D26: set by main() when --frames is on; None keeps the legacy transcript path.
FRAME_DIR = None


class Hooks:
    def __init__(self):
        self.commits = []
        self.rejections = []

    def committed(self, instance_id, delta):
        self.commits.append((instance_id, delta))

    def reject(self, code, detail):
        self.rejections.append((code, detail))


def say(line, quiet=False):
    if not quiet:
        print(line)


def write_json(path, payload):
    target = Path(path)
    if not target.is_absolute():
        target = ROOT / target
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")


def run_validation_cli(manifest_path):
    # D29: the validation CLI path comes from config/paths.json (single truth
    # source), not a hardcoded string in this tool.
    paths = json.loads((ROOT / "config" / "paths.json").read_text(encoding="utf-8"))
    cli = paths["validation_cli"]
    target = Path(cli)
    if not target.is_absolute():
        target = ROOT / target
    proc = subprocess.run(
        [sys.executable, str(target), str(manifest_path)],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    return proc.returncode, ((proc.stdout or "") + (proc.stderr or "")).strip()


def present(instance_id, meta, axes_before, axes_after, axis, delta, tick, quiet):
    """呈现层：只读快照，按 render_profile 输出元数据占位；绝不写账本。"""
    view = meta.get("presentation", {})
    say("PRESENT %s profile=%s pipeline=%s projection=%s lighting=%s hint=%s "
        "[active_pipeline]" % (
            instance_id, meta["id"], meta["pipeline"],
            view.get("projection", "?"), view.get("lighting", "?"),
            view.get("asset_hint", "?")), quiet)
    if meta.get("renderer_id") == "threejs_webgl":
        say("WEBGL-SCENE %s tick=%d axis=%s delta=%+d axes=%s -> %s "
            "(three.js story scene compiled, affects_settlement=false)" % (
                instance_id, tick, axis, delta, axes_before, axes_after), quiet)
    else:
        say("TEXT %s tick=%d axis=%s delta=%+d readout=%s -> %s" % (
            instance_id, tick, axis, delta, axes_before, axes_after), quiet)


def play_instance(instance_id, engine, hooks, run_id, *, tick=1, quiet=False):
    base = ROOT / "content" / "instances" / instance_id
    decl_path, mf_path = base / "instance.json", base / "settlement.json"
    if not decl_path.is_file() or not mf_path.is_file():
        raise RuntimeFailure("missing_instance_files:" + instance_id)

    # 1. 真实 loader
    inst = loader.load(decl_path)
    if inst.get("instance_id") != instance_id:
        raise RuntimeFailure("instance_id_mismatch:" + instance_id)

    # 2. render_profile 双真源一致性（loader stub 与 P5 注册表）
    rp = loader.render_profile(inst)
    meta = render.resolve_instance(inst)
    if not rp or meta is None or meta.get("id") != rp:
        raise RuntimeFailure("render_profile_drift:" + instance_id)
    say("LOAD %s render_profile=%s pipeline=%s" % (instance_id, rp, meta["pipeline"]), quiet)

    # 3. 真实词汇表 + 入场公证
    registry = vocabulary.load_all()
    ok, markers, _ = notary.admit(inst, engine.ledger().as_dict(),
                                  asset_library=set(registry))
    if not ok or not notary.steps_complete(markers):
        raise RuntimeFailure("admission_failed:" + instance_id)
    say("ADMIT %s markers=%s" % (instance_id, ",".join(markers)), quiet)

    # 4. 真实事件应用（轴只进实例局部快照，不进账本）
    h0 = digest(engine.ledger())
    axes_before = loader.axes_of(inst)
    axes_after, axis = loader.apply_event(inst, tick=tick)
    ev = next((e for e in inst.get("events", []) if e.get("tick") == tick), None)
    if ev is None or ev.get("axis") != axis:
        raise RuntimeFailure("event_axis_drift:%s:%d" % (instance_id, tick))
    if digest(engine.ledger()) != h0:
        raise RuntimeFailure("ledger_changed_before_settle:" + instance_id)
    say("EVENT %s tick=%d axis=%s delta=%+d axes=%s" % (
        instance_id, tick, axis, ev["delta"], axes_after), quiet)
    present(instance_id, meta, axes_before, axes_after, axis, ev["delta"], tick, quiet)

    # 4b. D26: compile per-tick render frames (read-only; no ledger contact).
    frames = []
    if FRAME_DIR is not None:
        for event in inst.get("events", []):
            compiled = render.compile_frame(
                inst, meta, event["tick"], event["axis"], event["delta"], event)
            if compiled is not None:
                frames.append(compiled)
        target = FRAME_DIR / instance_id
        target.mkdir(parents=True, exist_ok=True)
        write_json(target / "frames.json", {
            "instance_id": instance_id,
            "profile": rp,
            "renderer_id": meta.get("renderer_id"),
            "frames": frames,
        })
        say("FRAMES %s count=%d mode=%s" % (
            instance_id, len(frames),
            frames[0]["scene"].get("kind") or frames[0]["scene"].get("mode")
            if frames else "none"), quiet)

    # 5. 真实 CLI 校验副本自己的结算清单
    code, out = run_validation_cli(mf_path)
    if code != 0:
        raise RuntimeFailure("manifest_invalid:%s:%s" % (instance_id, out[:120]))
    say("VALIDATE %s cli=valid" % instance_id, quiet)

    # 6. 引擎独立重算 payout（副本不得直给）
    mf = json.loads(mf_path.read_text(encoding="utf-8"))
    if mf.get("instance_id") != instance_id:
        raise RuntimeFailure("manifest_id_mismatch:" + instance_id)
    claims = decode_claims(mf)
    # Runtime anchor: claims.score/volume must derive from the instance's own
    # declared volume. Without this, a tampered claims is self-consistent —
    # compute_payout and settle would both read the same forged number.
    declared_volume = inst["settlement_evidence"]["volume"]
    if claims["score"] != declared_volume or claims["volume"] != declared_volume:
        raise RuntimeFailure("claims_volume_drift:%s:%s" % (instance_id, declared_volume))
    expected_payout = compute_payout(claims)
    credits_before = engine.ledger().as_dict()["credits"]
    commits_before = len(hooks.commits)

    # 7. 唯一账本写入点
    engine.settle(
        dict(mf, idempotency_key="%s:%s" % (run_id, instance_id)),
        registry=registry,
        task_volume=inst["settlement_evidence"]["volume"])
    if len(hooks.commits) != commits_before + 1:
        raise RuntimeFailure("commit_count_drift:" + instance_id)

    h1 = digest(engine.ledger())
    credits_after = engine.ledger().as_dict()["credits"]
    if credits_after - credits_before != expected_payout or h1 == h0:
        raise RuntimeFailure("settle_drift:" + instance_id)
    say("SETTLE %s payout=%d credits=%d->%d sha=%s->%s" % (
        instance_id, expected_payout, credits_before, credits_after, h0[:12], h1[:12]), quiet)

    return {
        "instance_id": instance_id, "profile": rp, "pipeline": meta["pipeline"],
        "markers": list(markers), "tick": tick, "axis": axis,
        "delta": ev["delta"], "axes_before": axes_before, "axes_after": axes_after,
        "sha_before": h0, "sha_after": h1, "payout": expected_payout,
        "credits_before": credits_before, "credits_after": credits_after,
    }


def build_parser():
    p = argparse.ArgumentParser(description="Run instances through the real main-god pipeline")
    p.add_argument("--instances", nargs="+", default=["NIGHTWATCH07", "DOME07"])
    p.add_argument("--ledger", default="gates/fixtures/f3-ledger.json")
    p.add_argument("--tick", type=int, default=1)
    p.add_argument("--run-id", default=None)
    p.add_argument("--json", dest="json_path", default="evidence/play/last-run.json")
    p.add_argument("--save-ledger", default="evidence/play/last-ledger.json")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--frames", action="store_true",
                   help="compile per-tick render frames into evidence/p5/frames/<run_id>/")
    return p


def main(argv=None):
    global FRAME_DIR
    args = build_parser().parse_args(argv)
    FRAME_DIR = (ROOT / "evidence" / "p5" / "frames" / args.run_id) if args.frames else None
    run_id = args.run_id or "play-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    ledger_path = Path(args.ledger)
    if not ledger_path.is_absolute():
        ledger_path = ROOT / ledger_path
    initial = json.loads(ledger_path.read_text(encoding="utf-8"))
    if not isinstance(initial, dict) or "credits" not in initial:
        raise RuntimeFailure("invalid_ledger")

    hooks = Hooks()
    engine = Engine(initial, hooks=hooks)
    h_start = digest(engine.ledger())
    say("PLAY run=%s ledger=%s credits=%d sha=%s" % (
        run_id, args.ledger, initial["credits"], h_start[:12]), args.quiet)

    results = [play_instance(iid, engine, hooks, run_id,
                             tick=args.tick, quiet=args.quiet)
               for iid in args.instances]

    final = engine.ledger().as_dict()
    h_end = digest(engine.ledger())
    expected_credits = initial["credits"] + sum(r["payout"] for r in results)
    if final["credits"] != expected_credits or len(hooks.commits) != len(results):
        raise RuntimeFailure("final_ledger_drift")
    if hooks.rejections:
        raise RuntimeFailure("rejections:" + str(hooks.rejections[:2]))

    payload = {
        "run_id": run_id, "ledger_source": args.ledger,
        "instances": results,
        "commits": [list(c) for c in hooks.commits],
        "final_ledger": final,
        "ledger_sha_before": h_start, "ledger_sha_after": h_end,
        "verdict": "PASS",
    }
    write_json(args.json_path, payload)
    write_json(args.save_ledger, final)
    say("PLAY DONE runs=%d credits=%d sha=%s->%s commits=%s" % (
        len(results), final["credits"], h_start[:12], h_end[:12], payload["commits"]),
        args.quiet)
    say("PLAY RESULT PASS", False)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeFailure, Rejected, FileNotFoundError, ValueError, KeyError) as exc:
        print("PLAY RESULT FAIL %s" % exc)
        sys.exit(1)
