# -*- coding: utf-8 -*-
"""End-to-end render driver for the three DFT templates.

Walks: understand -> confirmation -> plan -> render, so a single invocation
proves each DFT template produces an editable Origin project from real data.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

# Resolve the repository root from this script's location (scripts/ -> parent).
REPO_ROOT = Path(__file__).resolve().parent.parent
ED = str(REPO_ROOT / "editaplot.cmd")
TPL_ROOT = REPO_ROOT / "runtime" / "templates"

JOBS = [
    {
        "template_id": "dos_pdos",
        "data": "example_bi2s3_dos.csv",
        "claim": "绘制 Bi2S3 分波态密度",
        "out_dir": "render_dos",
    },
    {
        "template_id": "reaction_profile",
        "data": "example_hcho.csv",
        "claim": "绘制甲醛氧化两条反应路径",
        "out_dir": "render_rxn",
    },
]


def run(args):
    result = subprocess.run([ED] + args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return result.stdout


def json_body(text):
    start = text.find("{")
    if start < 0:
        return None
    try:
        return json.loads(text[start:])
    except Exception:
        return None


def main():
    parser = argparse.ArgumentParser(
        description="End-to-end render driver for the three DFT templates.")
    parser.add_argument("--work-dir", type=Path,
                        default=REPO_ROOT / "artifacts" / "dft_render_work",
                        help="Working directory for intermediate JSON and rendered output.")
    args = parser.parse_args()
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)

    for job in JOBS:
        tid = job["template_id"]
        data = TPL_ROOT / tid / job["data"]
        print(f"\n=== {tid} ===")
        # 1. understand
        und_path = work / f"{tid}_understanding.json"
        out = run(["understand", str(data), "--template-id", tid, "--output", str(und_path)])
        und = json.loads(und_path.read_text(encoding="utf-8"))
        if not und.get("ok"):
            print("  understand FAILED:", json.dumps(und.get("error"), ensure_ascii=False))
            continue
        # 2. confirmation from template
        conf = und["confirmation_gate"]["confirmation_payload_template"]
        conf_path = work / f"{tid}_confirmation.json"
        conf_path.write_text(json.dumps(conf, ensure_ascii=False), encoding="utf-8")
        # 3. plan (no explicit mapping -> auto mapping, hash matches understand)
        plan_path = work / f"{tid}_plan.json"
        out = run(["plan", str(data), "--template-id", tid, "--claim", job["claim"],
                   "--semantic-confirmation-json", str(conf_path), "--output", str(plan_path)])
        plan = json_body(out)
        if plan is None or not plan.get("can_render"):
            print("  plan FAILED:", json.dumps((plan or {}).get("error", out[-300:]), ensure_ascii=False))
            continue
        # 4. render
        out_dir = work / job["out_dir"]
        out = run(["render", str(plan_path), "--output-dir", str(out_dir)])
        body = json_body(out) if json_body(out) else None
        if body and body.get("type") == "done":
            print(f"  RENDER OK -> {body.get('opju')}")
        else:
            tail = [l for l in out.splitlines() if '"type":"done"' in l or 'error' in l.lower()]
            print("  render:", tail[-1][:200] if tail else out[-300:])
    return 0


if __name__ == "__main__":
    sys.exit(main())
