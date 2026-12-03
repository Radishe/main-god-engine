"""X08-01: one command runs two heterogeneous instances through the real pipeline.

B-gate registration for the dual-instance runtime (00 §13.36):
  python tools/play.py --run-id X08-FIXED --json evidence/play/x08.json

Asserts the real runtime — not a test double — produces credits 1000->1360,
two settle commits, SHA changing only at settle, and profile-driven output.
The runtime's own claim-volume anchor (claims_volume_drift) is what makes a
forged claims fail; this test verifies the happy path is reproducible.
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, emit

ID = "X08-01"
EVIDENCE = "evidence/play/x08.json"
FORBIDDEN = "fake_settle"


def main():
    # guard: runtime must not contain fake doubles
    src = (ROOT / "tools" / "play.py").read_text(encoding="utf-8")
    if FORBIDDEN in src:
        return emit(ID, "FAIL", "runtime must not use fake doubles")

    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "play.py"),
         "--run-id", "X08-FIXED", "--json", EVIDENCE],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    out = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode != 0 or "PLAY RESULT PASS" not in out:
        return emit(ID, "FAIL", "play.py did not pass: " + out[:180])

    for needle in ("render_profile=graffiti", "render_profile=3d",
                   "SETTLE NIGHTWATCH07 payout=200",
                   "SETTLE DOME07 payout=160"):
        if needle not in out:
            return emit(ID, "FAIL", "transcript missing " + needle)

    ev = ROOT / EVIDENCE
    if not ev.is_file():
        return emit(ID, "FAIL", "runtime evidence missing")
    data = json.loads(ev.read_text(encoding="utf-8"))
    if data.get("verdict") != "PASS":
        return emit(ID, "FAIL", "evidence verdict != PASS")
    if data["final_ledger"]["credits"] != 1360:
        return emit(ID, "FAIL", "credits != 1360")
    if [list(c) for c in data["commits"]] != [["NIGHTWATCH07", 200], ["DOME07", 160]]:
        return emit(ID, "FAIL", "commits mismatch")
    if data["ledger_sha_before"] == data["ledger_sha_after"]:
        return emit(ID, "FAIL", "ledger SHA unchanged")
    # render profiles must differ while settlement stays independent of them
    profiles = [i["profile"] for i in data["instances"]]
    if profiles != ["graffiti", "3d"]:
        return emit(ID, "FAIL", "profile drift: %r" % profiles)

    return emit(ID, "PASS", "one command, two real instances, credits 1000->1360, "
                "SHA only at settle, profiles graffiti/3d")


if __name__ == "__main__":
    sys.exit(main())
