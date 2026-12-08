#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""反应自由能路径出版级绘图（可编辑 SVG + PDF + PNG）。

输入：宽表 CSV，首列为反应坐标（数值序号或中间体名），后续列为各路径的相对能量（eV）。

用法:
  python reaction_profile_figure.py --data example_hcho.csv \
      --labels "IS,TS,INT,FS" --out reaction --formats svg,pdf,png
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="宽表 CSV：坐标列 + 各路径能量列")
    ap.add_argument("--labels", help="逗号分隔的中间体名，覆盖 X 刻度（如 IS,TS,INT,FS）")
    ap.add_argument("--out", default="reaction_profile", help="输出文件名（不含后缀）")
    ap.add_argument("--formats", default="svg,pdf,png")
    ap.add_argument("--dpi", type=int, default=600)
    ap.add_argument("--ylabel", default="Relative energy (eV)")
    ap.add_argument("--xlabel", default="Reaction coordinate")
    args = ap.parse_args(argv)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import AutoMinorLocator

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.linewidth": 1.1,
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.top": True,
        "ytick.right": True,
        "svg.fonttype": "none",   # 文字保留为可编辑 text 元素
        "pdf.fonttype": 42,
    })

    # ---------------- 读数据
    rows = list(csv.reader(open(args.data, encoding="utf-8")))
    header = rows[0]
    body = rows[1:]
    coord_raw = [r[0] for r in body]
    paths = {header[j]: [float(r[j]) for r in body] for j in range(1, len(header))}

    # 坐标：数值还是文本？
    try:
        xs = [float(c) for c in coord_raw]
        numeric_x = True
    except ValueError:
        numeric_x = False
        xs = list(range(len(coord_raw)))

    labels = args.labels.split(",") if args.labels else (coord_raw if not numeric_x else [str(c) for c in coord_raw])

    # ---------------- 配色（dft_energy 顶刊色系）+ 线型冗余编码
    palette = ["#2C3E50", "#E74C3C", "#F39C12", "#27AE60", "#3498DB", "#9B59B6"]
    markers = ["o", "s", "^", "D", "v", "P"]
    linestyles = ["-", "--", "-.", ":", "-", "--"]

    fig, ax = plt.subplots(figsize=(4.6, 3.6))

    # 零点参考线
    ax.axhline(0, color="#9aa0a6", lw=0.9, ls=(0, (4, 4)), zorder=1)

    for idx, (name, E) in enumerate(paths.items()):
        c = palette[idx % len(palette)]
        m = markers[idx % len(markers)]
        ls = linestyles[idx % len(linestyles)]
        ax.plot(xs, E, ls, color=c, lw=2.0, marker=m, ms=7,
                mec="white", mew=1.2, zorder=4, label=name)

    # X 轴刻度
    if numeric_x:
        ax.set_xticks(xs)
        ax.set_xticklabels(labels, fontsize=11)
    else:
        ax.set_xticks(xs)
        ax.set_xticklabels(labels, fontsize=11)

    ax.set_xlabel(args.xlabel, fontsize=12)
    ax.set_ylabel(args.ylabel, fontsize=12)
    ax.yaxis.set_minor_locator(AutoMinorLocator(2))
    ax.tick_params(labelsize=10)

    # 图例（无边框，右上）
    ax.legend(fontsize=9, frameon=False, loc="best")

    fig.tight_layout()
    out_base = Path(args.out)
    out_base.parent.mkdir(parents=True, exist_ok=True)
    for fmt in [f.strip().lstrip(".") for f in args.formats.split(",") if f.strip()]:
        p = out_base.with_suffix(f".{fmt}")
        fig.savefig(p, dpi=args.dpi, bbox_inches="tight", facecolor="white")
        print(f"[出图] {p}")
    svg = out_base.with_suffix(".svg")
    if svg.exists():
        print(f"[可编辑] {svg} (矢量)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
