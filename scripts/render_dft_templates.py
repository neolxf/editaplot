# -*- coding: utf-8 -*-
"""End-to-end render driver for the three DFT templates.

Walks: understand -> confirmation -> plan -> render, so a single invocation
proves each DFT template produces an editable Origin project from real data.

Works in two layouts:

* inside an engine checkout (``<root>/scripts/render_dft_templates.py``) -- the
  root is derived from this file's location;
* inside a Skill package, where the engine lives elsewhere -- pass
  ``--engine-home`` or set ``EDITAPLOT_ENGINE_HOME`` (a repository root, or the
  ``runtime`` directory inside it).
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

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


def _is_engine_root(path: Path) -> bool:
    return (path / "editaplot.cmd").is_file() and (path / "runtime" / "templates").is_dir()


def _is_engine_runtime(path: Path) -> bool:
    return (path / "templates").is_dir() and (path / "src" / "origin_sciplot").is_dir()


def resolve_engine_root(explicit=None) -> Path:
    """Locate the engine root without assuming this file sits inside it."""
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    env_value = os.environ.get("EDITAPLOT_ENGINE_HOME")
    if env_value:
        candidates.append(Path(env_value))
    # Layout A: skill package -> scripts/ is not next to the engine.
    # Layout B: engine checkout -> scripts/ parent is the engine root.
    candidates.append(Path(__file__).resolve().parent.parent)

    for candidate in candidates:
        try:
            resolved = candidate.expanduser().resolve()
        except OSError:
            continue
        if _is_engine_root(resolved):
            return resolved
        if _is_engine_runtime(resolved):
            return resolved.parent
    raise SystemExit(
        "无法定位 EditaPlot 引擎根目录。请用 --engine-home 指向引擎仓库根"
        "（含 editaplot.cmd 的目录），或设置环境变量 EDITAPLOT_ENGINE_HOME。")


def run(ed: Path, args):
    result = subprocess.run([str(ed)] + args, capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    return result.stdout


def json_body(text):
    start = text.find("{")
    if start < 0:
        return None
    try:
        return json.loads(text[start:])
    except Exception:
        return None


def find_done(text):
    """The CLI streams one JSON object per line; pick the final ``done`` record."""
    fallback = None
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        if obj.get("type") == "done":
            fallback = obj
    if fallback is not None:
        return fallback
    return json_body(text)


def main():
    parser = argparse.ArgumentParser(
        description="End-to-end render driver for the three DFT templates.")
    parser.add_argument("--engine-home", default=None,
                        help="EditaPlot engine root (the folder holding editaplot.cmd). "
                             "Defaults to EDITAPLOT_ENGINE_HOME or this script's parent.")
    parser.add_argument("--work-dir", type=Path, default=None,
                        help="Working directory for intermediate JSON and rendered output.")
    args = parser.parse_args()

    root = resolve_engine_root(args.engine_home)
    ed = root / "editaplot.cmd"
    tpl_root = root / "runtime" / "templates"
    work = (args.work_dir or (root / "artifacts" / "dft_render_work")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    print(f"引擎根目录: {root}")
    print(f"工作目录  : {work}")

    for job in JOBS:
        tid = job["template_id"]
        data = tpl_root / tid / job["data"]
        if not data.is_file():
            print(f"\n=== {tid} ===\n  跳过：示例数据不存在 {data}")
            continue
        print(f"\n=== {tid} ===")
        # 1. understand
        und_path = work / f"{tid}_understanding.json"
        run(ed, ["understand", str(data), "--template-id", tid, "--output", str(und_path)])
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
        out = run(ed, ["plan", str(data), "--template-id", tid, "--claim", job["claim"],
                       "--semantic-confirmation-json", str(conf_path), "--output", str(plan_path)])
        plan = json_body(out)
        if plan is None or not plan.get("can_render"):
            print("  plan FAILED:", json.dumps((plan or {}).get("error", out[-300:]), ensure_ascii=False))
            continue
        # 4. render
        out_dir = work / job["out_dir"]
        out = run(ed, ["render", str(plan_path), "--output-dir", str(out_dir)])
        body = find_done(out)
        if body and body.get("type") == "done":
            print(f"  RENDER OK -> {body.get('opju')}")
        else:
            tail = [line for line in out.splitlines()
                    if '"type":"done"' in line or "error" in line.lower()]
            print("  render:", tail[-1][:200] if tail else out[-300:])
    return 0


if __name__ == "__main__":
    sys.exit(main())
