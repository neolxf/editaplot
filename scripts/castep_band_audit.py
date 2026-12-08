#!/usr/bin/env python
"""
CASTEP 数据审计器 —— 判断"这份数据到底能不能画能带图/算带隙"

背景（2026-11 实测结论）：
  1. Materials Studio 导出的 .cell 若没有 <BS|SPECTRAL>_KPOINT_(PATH|LIST) 块，
     sumo-bandplot 会直接 sys.exit()：「Could not find start of k-point block」。
  2. 即使有 SPECTRAL_KPOINT_LIST，MS 常把 SCF 的 k 点原样复制进去，
     此时本征值来自 IBZ 采样点而非高对称路径，画出来的"能带"无物理意义。
  3. .bands 文件内部单位不统一：eigenvalues 是 eV，e_fermi 是 Hartree。
     .castep_bin 的 eigenvalues / fermi_energy 都是 Hartree。

用法：
    python castep_band_audit.py <root> [<root> ...] [--csv out.csv] [--md out.md]
                                [--gap] [--depth N]

输出：每个体系一行，含 verdict（可画 / 不可画 / 缺失）
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import sys
from pathlib import Path

HA_TO_EV = 27.211386245988

# ---------------------------------------------------------------- 解析工具

def _read_text(path: Path, limit: int = 400_000) -> str:
    try:
        with open(path, "r", errors="ignore") as fh:
            return fh.read(limit)
    except OSError:
        return ""


def _cell_block(text: str, name: str) -> list[str] | None:
    """取 %BLOCK <name> ... %ENDBLOCK 的行（不含首尾）"""
    pat = re.compile(
        rf"^%block\s+{name}\s*$(.*?)^%endblock", re.IGNORECASE | re.MULTILINE | re.DOTALL
    )
    m = pat.search(text)
    if not m:
        return None
    return [ln for ln in m.group(1).strip().splitlines() if ln.strip()]


def _kpoint_rows(rows: list[str]) -> list[tuple[float, ...]]:
    out = []
    for ln in rows:
        parts = ln.split("!")[0].split()
        if len(parts) >= 3:
            try:
                out.append(tuple(round(float(x), 6) for x in parts[:3]))
            except ValueError:
                continue
    return out


def _is_highsym(k: tuple[float, ...], tol: float = 1e-3) -> bool:
    """每个分量是否为 0 或 ±0.5（高对称点特征）"""
    return all(abs(x) < tol or abs(abs(x) - 0.5) < tol for x in k)


def is_kpath(rows: list[str]) -> tuple[bool, int]:
    """判断 k 点是否沿高对称路径直线插值，返回 (是否路径, 最长共线段点数)。

    两道门槛缺一不可：
      1) 连续多点沿同一方向推进（Γ→Z 用 6 个点切分）；
      2) 该共线段的两端落在高对称点上（分量为 0 或 ±0.5）。
    只查第 1 条会把 Monkhorst-Pack 网格误判为路径——网格沿某一维按
    1/6、3/12… 均匀扫描，同样"共线"，但端点永远不落在 0/±0.5 上。
    """
    k = _kpoint_rows(rows)
    if len(k) < 4:
        return False, len(k)

    import numpy as np

    dirs, idx = [], []
    for i, (a, b) in enumerate(zip(k, k[1:])):
        v = np.array(b) - np.array(a)
        n = np.linalg.norm(v)
        if n > 1e-9:
            dirs.append(v / n)
            idx.append(i)
    if len(dirs) < 3:
        return False, len(k)

    # 找最长同向段（在 dirs 下标空间）
    best_len, best_span, cur = 1, (0, 0), 1
    for i in range(1, len(dirs)):
        if abs(float(np.dot(dirs[i - 1], dirs[i]))) > 0.9986:
            cur += 1
            if cur > best_len:
                best_len, best_span = cur, (i - cur + 1, i)
        else:
            cur = 1

    if best_len < 2:
        return False, 2

    a_i, b_i = best_span
    k_start = k[idx[a_i]]              # 段起点
    k_end = k[idx[b_i] + 1]            # 段终点
    if not (_is_highsym(k_start) and _is_highsym(k_end)):
        return False, best_len + 1
    return True, best_len + 1


def parse_cell(path: Path) -> dict:
    """解析 .cell：k 点列表、spectral 列表、是否有路径块、是否有标签"""
    text = _read_text(path)
    info = {
        "cell_has_spectral": False,
        "cell_has_kpoints": False,
        "cell_path_equals_scf": None,
        "cell_has_labels": False,
        "cell_n_spectral": 0,
        "cell_is_kpath": None,
        "cell_kpath_run": None,
    }
    spec = _cell_block(text, r"(?:bs|spectral)_kpoints?_(?:path|list)")
    scf = _cell_block(text, r"kpoints_list")
    if spec is not None:
        info["cell_has_spectral"] = True
        info["cell_n_spectral"] = len(spec)
        info["cell_has_labels"] = any("!" in ln for ln in spec)
        ok, run = is_kpath(spec)
        info["cell_is_kpath"] = ok
        info["cell_kpath_run"] = run
    if scf is not None:
        info["cell_has_kpoints"] = True
    if spec is not None and scf is not None:
        info["cell_path_equals_scf"] = _kpoint_rows(spec) == _kpoint_rows(scf)
    return info


def parse_param(path: Path) -> dict:
    text = _read_text(path)
    out = {}
    for key in ("task", "spectral_task", "spectral_nbands", "spin_polarized",
                "smearing_width", "fixed_nbands", "pdos_calculate_weights"):
        m = re.search(rf"^\s*{key}\s*:\s*(\S+)", text, re.IGNORECASE | re.MULTILINE)
        if m:
            out[key] = m.group(1)
    return out


def parse_bands_header(path: Path) -> dict:
    info = {"nk": None, "nb": None, "nspin": None, "nelec": None, "efermi_ha": None}
    with open(path, "r", errors="ignore") as fh:
        for _ in range(12):
            ln = fh.readline()
            if not ln:
                break
            low = ln.lower()
            try:
                if low.startswith("number of k-points"):
                    info["nk"] = int(ln.split()[-1])
                elif low.startswith("number of eigenvalues"):
                    info["nb"] = int(ln.split()[-1])
                elif low.startswith("number of spin"):
                    info["nspin"] = int(ln.split()[-1])
                elif low.startswith("number of electrons"):
                    info["nelec"] = float(ln.split()[-1])
                elif low.startswith("fermi energy"):
                    info["efermi_ha"] = float(ln.split()[-1])
            except (ValueError, IndexError):
                continue
    return info


# ---------------------------------------------------------------- 带隙（可选）

def compute_gap(castep_bin: Path) -> dict | None:
    """从 .castep_bin 算 VBM/CBM/带隙。eigenvalues 单位为 Hartree。"""
    try:
        import numpy as np
        from castepxbin import read_castep_bin
    except ImportError:
        return {"error": "castepxbin 不可用"}
    try:
        d = read_castep_bin(str(castep_bin))
    except Exception as exc:  # noqa: BLE001
        return {"error": f"读取失败: {exc}"}

    eig = np.asarray(d["eigenvalues"], dtype=float)   # (nb, nk, nspin)
    occ = np.asarray(d["occupancies"], dtype=float)
    nspin = eig.shape[2]
    Ef = float(d.get("fermi_energy", 0.0)) * HA_TO_EV

    res = {"nspin": nspin, "Ef_eV": round(Ef, 3), "partial_occ": False}
    vbm, cbm = -1e9, 1e9
    for s in range(nspin):
        E = eig[:, :, s] * HA_TO_EV
        O = occ[:, :, s]
        if np.any((O > 0.02) & (O < 0.98)):
            res["partial_occ"] = True
        occ_mask = O > 0.5
        if occ_mask.any():
            vbm = max(vbm, float(E[occ_mask].max()))
        if (~occ_mask).any():
            cbm = min(cbm, float(E[~occ_mask].min()))
    if vbm < -1e8 or cbm > 1e8:
        res["gap_type"] = "无法判定"
        return res

    gap = cbm - vbm
    res.update(
        VBM_eV=round(vbm, 3),
        CBM_eV=round(cbm, 3),
        gap_eV=round(gap, 3),
        gap_type="直接" if gap > 0 else "金属/负带隙",
    )
    return res


# ---------------------------------------------------------------- 主扫描

def audit_system(bands: Path) -> dict:
    """bands 指向一个 .bands 文件；同目录同前缀的其他文件一并检查"""
    prefix = bands.with_suffix("")
    cell = prefix.with_suffix(".cell")
    param = prefix.with_suffix(".param")
    cb = prefix.with_suffix(".castep_bin")

    row = {
        "system": str(prefix),
        "has_cell": cell.exists(),
        "has_param": param.exists(),
        "has_castep_bin": cb.exists(),
    }
    row.update(parse_bands_header(bands))

    if cell.exists():
        row.update(parse_cell(cell))
    if param.exists():
        pm = parse_param(param)
        row["task"] = pm.get("task", "")
        row["spectral_task"] = pm.get("spectral_task", "")
        row["smearing_width"] = pm.get("smearing_width", "")
    else:
        row["task"] = row["spectral_task"] = row["smearing_width"] = ""

    # --- verdict -----------------------------------------------------
    if not row["has_cell"]:
        verdict, why = "不可画", "缺 .cell，sumo 无法取高对称点，且会直接退出"
    elif not row.get("cell_has_spectral"):
        verdict, why = "不可画", "cell 无 BS/SPECTRAL_KPOINT_(PATH|LIST) 块"
    elif not row.get("cell_is_kpath"):
        verdict, why = (
            "不可画(采样点)",
            f"spectral 块 {row.get('cell_n_spectral')} 点非共线插值，是 SCF/IBZ 采样",
        )
    elif not row.get("cell_has_labels"):
        verdict, why = "可画(缺标签)", "有真 k 路径但 cell 中无 '! label' 注释"
    else:
        run = row.get("cell_kpath_run") or 0
        verdict, why = "可画", f"真 k 路径，最长共线段 {run} 点"

    # 路径点数太少也提示
    nk = row.get("nk") or 0
    if verdict.startswith("可画") and nk < 10:
        verdict, why = "可画(精度低)", f"仅 {nk} 个 k 点（{why}）"

    row["verdict"] = verdict
    row["reason"] = why

    if row["has_castep_bin"]:
        row.update(compute_gap(cb) or {})
    return row


FIELDS = [
    "system", "verdict", "reason", "task", "spectral_task", "nk", "nb", "nspin", "cell_is_kpath", "cell_kpath_run",
    "nelec", "efermi_ha", "cell_has_spectral", "cell_has_labels",
    "cell_path_equals_scf", "cell_n_spectral", "smearing_width",
    "Ef_eV", "VBM_eV", "CBM_eV", "gap_eV", "gap_type", "partial_occ", "error",
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="CASTEP 能带数据审计")
    ap.add_argument("roots", nargs="+", help="搜索根目录")
    ap.add_argument("--csv", help="输出 CSV 路径")
    ap.add_argument("--md", help="输出 Markdown 报告路径")
    ap.add_argument("--gap", action="store_true", help="同时从 .castep_bin 计算带隙（较慢）")
    ap.add_argument("--depth", type=int, default=8, help="最大递归深度（默认 8）")
    args = ap.parse_args(argv)

    found: list[Path] = []
    for root in args.roots:
        rp = Path(root)
        if not rp.exists():
            print(f"[跳过] 不存在: {rp}", file=sys.stderr)
            continue
        base_depth = len(rp.parts)
        for dirpath, dirnames, filenames in os.walk(rp):
            if len(Path(dirpath).parts) - base_depth >= args.depth:
                dirnames[:] = []
            for fn in filenames:
                if fn.lower().endswith(".bands"):
                    found.append(Path(dirpath) / fn)

    if not found:
        print("未找到任何 .bands 文件", file=sys.stderr)
        return 1

    rows = []
    for b in sorted(set(found)):
        if not args.gap:
            # 不读二进制时也保留字段
            r = audit_system(b)
            rows.append(r)
        else:
            rows.append(audit_system(b))

    # CSV
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        print(f"[CSV] {args.csv}")

    # Markdown
    from collections import Counter
    cnt = Counter(r["verdict"] for r in rows)
    lines = [
        "# CASTEP 能带数据审计",
        "",
        f"扫描到 **{len(rows)}** 个 `.bands` 文件",
        "",
        "| 判定 | 数量 |",
        "|---|---|",
    ]
    for k, v in cnt.most_common():
        lines.append(f"| {k} | {v} |")
    lines += ["", "| 体系 | 判定 | nk | nb | 说明 |", "|---|---|---|---|---|"]
    for r in rows:
        name = Path(r["system"]).name
        lines.append(
            f"| {name} | {r['verdict']} | {r.get('nk','-')} | {r.get('nb','-')} | {r['reason']} |"
        )
    if args.gap:
        lines += ["", "## 带隙（来自 .castep_bin）", "",
                  "| 体系 | Ef(eV) | VBM | CBM | Gap(eV) | 部分占据 |",
                  "|---|---|---|---|---|---|"]
        for r in rows:
            if "gap_eV" in r:
                lines.append(
                    f"| {Path(r['system']).name} | {r.get('Ef_eV','-')} | {r.get('VBM_eV','-')} "
                    f"| {r.get('CBM_eV','-')} | {r.get('gap_eV','-')} | {r.get('partial_occ','-')} |"
                )
    md = "\n".join(lines)
    if args.md:
        Path(args.md).write_text(md, encoding="utf-8")
        print(f"[MD] {args.md}")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
