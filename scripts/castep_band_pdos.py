#!/usr/bin/env python
"""
Bi2S3 能带 + PDOS 双面板图（CASTEP 原生输出 → 出版级）

数据来源：
  *.bands      CASTEP 能带（eigenvalues 单位 eV，e_fermi 单位 Hartree）
  *.cell       高对称点标签取自 %BLOCK BS_KPOINT_PATH
  *.pdos_bin   CASTEP 投影态密度（castepxbin 读取）

用法:
  python castep_band_pdos.py --bands X_BandStr.bands --cell X_BS.cell \
      --pdos X_DOS.pdos_bin --dos-bands X_DOS.bands --out fig.png
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np


HA_TO_EV = 27.211386245988


# ------------------------------------------------------------------ 读能带
def read_band_structure(bands: Path, cell: Path):
    """返回 (x_distance, E_eV[nb, nk], kpoints[3,nk], e_fermi_eV, nocc)"""
    from pymatgen.electronic_structure.core import Spin
    from sumo.io.castep import band_structure, read_bands_header

    hdr = read_bands_header(str(bands))
    nelec = float(np.ravel(hdr["n_electrons"])[0])
    nspin = int(np.ravel(hdr["n_spins"])[0])
    bs = band_structure(str(bands), cell_file=str(cell) if cell.exists() else None)
    E = np.asarray(bs.bands[Spin.up], dtype=float)          # (nb, nk)
    kpts = np.asarray([list(k.frac_coords) for k in bs.kpoints], dtype=float).T
    lat = read_lattice_from_cell(cell) if cell.exists() else None
    if lat is not None:
        x = kpath_distance(kpts, lat)                      # (nk,) 自算，规避 pymatgen 长轴 bug
    else:
        x = np.asarray(bs.distance, dtype=float)

    # 高对称点标签（原样返回 dict: {label: PeriodicSite}）
    labels = list((bs.labels_dict or {}).items())

    # 占据带数由 e_fermi 判定更稳（eigenvalues 已是 eV）
    ef = bs.efermi
    return x, E, kpts, ef, labels, nelec, nspin


def read_lattice_from_cell(cell: Path) -> np.ndarray | None:
    """从 .cell 的 %BLOCK LATTICE_CART 读 3x3 晶格（Å）"""
    import re
    txt = cell.read_text(errors="ignore")
    m = re.search(r"%block\s+lattice_cart\s*(.*?)%endblock", txt, re.I | re.S)
    if not m:
        return None
    rows = []
    for ln in m.group(1).strip().splitlines():
        p = ln.split()
        if len(p) >= 3:
            try:
                rows.append([float(x) for x in p[:3]])
            except ValueError:
                continue
    return np.array(rows) if len(rows) == 3 else None


def kpath_distance(kpts: np.ndarray, lattice: np.ndarray) -> np.ndarray:
    """kpts(3,nk) 分数坐标 -> 累积笛卡尔距离（2π 约定）。

    不用 pymatgen 的 bs.distance：实测它在正交长轴（a=25.9 Å）上会把
    相邻步长算成 0，导致该段在图上宽度为 0、标签重叠。
    """
    inv = np.linalg.inv(lattice)              # 行向量为 a1,a2,a3
    cart = (2 * np.pi) * (inv @ kpts)         # (3,nk) 笛卡尔 k
    d = np.linalg.norm(np.diff(cart, axis=1), axis=0)
    return np.concatenate([[0.0], np.cumsum(d)])


def nocc_from_fermi(E: np.ndarray, ef: float) -> int:
    """占据带数：所有 k 点上都低于费米能的带数（取各 k 点计数的最大值）"""
    return int((E <= ef).sum(axis=0).max())


def nocc_from_electrons(nelec: float, nspin: int = 1) -> int:
    """非自旋极化: nelec/2；自旋极化: nelec（每个自旋通道各占一半）"""
    return int(round(nelec / 2.0 / nspin))


# ------------------------------------------------------------------ 读 PDOS
def read_pdos(pdos_file: Path, elem_names: dict[int, str]):
    """返回 {元素: {am: weights[nb, nk]}}，am 0=s 1=p 2=d"""
    from castepxbin import read_pdos_bin

    d = read_pdos_bin(str(pdos_file))
    W = np.asarray(d["pdos_weights"], dtype=float)[:, :, :, 0]   # (norb, nb, nk)
    sp = np.asarray(d["species"]).ravel()
    am = np.asarray(d["am_channel"]).ravel()

    out: dict[str, dict[int, np.ndarray]] = {}
    for sid in sorted(set(sp.tolist())):
        name = elem_names.get(int(sid), f"sp{sid}")
        out[name] = {}
        for a in sorted(set(am[sp == sid].tolist())):
            m = (sp == sid) & (am == a)
            out[name][int(a)] = W[m].sum(axis=0)               # (nb, nk)
    return out, d


# ------------------------------------------------------------------ Gaussian 展宽
def broaden(E: np.ndarray, W: np.ndarray, kweights: np.ndarray,
            grid: np.ndarray, sigma: float) -> np.ndarray:
    """E:(nb,nk) W:(nb,nk) -> DOS(grid)"""
    dos = np.zeros_like(grid)
    norm = 1.0 / (sigma * np.sqrt(2 * np.pi))
    for ik in range(E.shape[1]):
        w = kweights[ik] if kweights is not None else 1.0 / E.shape[1]
        e = E[:, ik]
        ww = W[:, ik]
        g = np.exp(-0.5 * ((grid[:, None] - e[None, :]) / sigma) ** 2) * norm
        dos += w * (g @ ww)
    return dos


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--bands", required=True, help="能带 .bands（沿路径）")
    ap.add_argument("--cell", required=True, help="含 BS_KPOINT_PATH 的 .cell")
    ap.add_argument("--pdos", help=".pdos_bin")
    ap.add_argument("--dos-bands", help="DOS 计算对应的 .bands（取能量轴）")
    ap.add_argument("--elements", default="Bi,S")
    ap.add_argument("--sigma", type=float, default=0.08, help="展宽 eV")
    ap.add_argument("--erange", type=float, nargs=2, default=(-4.0, 5.0))
    ap.add_argument("--out", default="band_pdos", help="输出文件名（不含后缀）")
    ap.add_argument("--formats", default="svg,pdf,png", help="逗号分隔的输出格式")
    ap.add_argument("--dpi", type=int, default=600)
    args = ap.parse_args(argv)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import AutoMinorLocator

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "axes.linewidth": 0.9,
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.top": True,
        "ytick.right": True,
        # 保留 SVG 文字为可编辑 text 元素（而非转路径），便于 Inkscape/AI 编辑
        "svg.fonttype": "none",
        "pdf.fonttype": 42,  # TrueType，PDF 文字可编辑
    })

    # ---------------- 能带
    x, E, kpts, ef, labels, nelec, nspin = read_band_structure(Path(args.bands), Path(args.cell))
    nocc = nocc_from_electrons(nelec, nspin)
    if not (0 < nocc < E.shape[0]):
        nocc = nocc_from_fermi(E, ef)
    vbm = E[:nocc].max()
    E = E - vbm
    print(f"[能带] nb={E.shape[0]} nk={E.shape[1]} nocc={nocc} E_fermi={ef:.3f} eV  VBM 已归零")

    has_dos = args.pdos and Path(args.pdos).exists()
    if has_dos:
        # DOS 计算本身的能量轴（另一个 .bands）
        if args.dos_bands and Path(args.dos_bands).exists():
            from pymatgen.electronic_structure.core import Spin
            from sumo.io.castep import read_bands_header, read_bands_eigenvalues
            h = read_bands_header(args.dos_bands)
            kp2, kw2, eig2 = read_bands_eigenvalues(args.dos_bands, h)
            Ed = np.asarray(eig2[Spin.up], dtype=float)
            kw2 = np.asarray(kw2, dtype=float).ravel() if kw2 is not None else None
            ef2 = float(np.ravel(h["e_fermi"])[0]) * 2 * HA_TO_EV
            ne2 = float(np.ravel(h["n_electrons"])[0])
            ns2 = int(np.ravel(h["n_spins"])[0])
            nocc2 = nocc_from_electrons(ne2, ns2)
            if not (0 < nocc2 < Ed.shape[0]):
                nocc2 = nocc_from_fermi(Ed, ef2)
            Ed = Ed - Ed[:nocc2].max()
            print(f"[DOS ] nb={Ed.shape[0]} nk={Ed.shape[1]} nocc={nocc2} E_fermi={ef2:.3f} eV")
        else:
            Ed, kw2 = E, None
        elem_names = {1: args.elements.split(",")[0], 2: args.elements.split(",")[-1]}
        pdos, _ = read_pdos(Path(args.pdos), elem_names)
        print("[PDOS] 元素:", {k: {a: v.shape for a, v in d.items()} for k, d in pdos.items()})

    # ---------------- 画布
    if has_dos:
        fig, (ax1, ax2) = plt.subplots(
            1, 2, figsize=(7.0, 3.4), sharey=True,
            gridspec_kw={"width_ratios": [1.55, 1.0], "wspace": 0.09},
        )
    else:
        fig, ax1 = plt.subplots(figsize=(3.7, 3.4))
        ax2 = None

    # 左：能带
    for ib in range(E.shape[0]):
        color = "#1f4e9c" if ib < nocc else "#c0392b"
        ax1.plot(x, E[ib], color=color, lw=0.75, alpha=0.95)
    ax1.axhline(0, color="gray", lw=0.6, ls="--", zorder=0)

    # 高对称点竖线 + 标签
    ticks, names = [], []
    for lab, site in labels:
        fc = np.asarray(site.frac_coords, dtype=float)
        idx = int(np.argmin(np.linalg.norm(kpts.T - fc, axis=1)))
        ticks.append(float(x[idx]))
        names.append(r"$\Gamma$" if lab.strip("\\") in ("Gamma", "G") else lab)
    order = np.argsort(ticks)
    ticks = [ticks[i] for i in order]
    names = [names[i] for i in order]
    # 去重：同一位置的标签只保留第一个
    uniq_t, uniq_n, seen = [], [], set()
    for t, n in zip(ticks, names):
        key = round(t, 6)
        if key in seen:
            continue
        seen.add(key)
        uniq_t.append(t)
        uniq_n.append(n)
    ticks, names = uniq_t, uniq_n
    for t in ticks:
        ax1.axvline(t, color="k", lw=0.55, zorder=0)
    ax1.set_xticks(ticks)
    ax1.set_xticklabels(names, fontsize=11)
    ax1.set_xlim(x.min(), x.max())
    ax1.set_ylabel("Energy (eV)")
    ax1.set_ylim(*args.erange)
    ax1.yaxis.set_minor_locator(AutoMinorLocator(2))

    # 右：PDOS
    if has_dos:
        grid = np.linspace(*args.erange, 1200)
        styles = {
            ("Bi", 0): ("#2e7d32", "-", "Bi $s$"),
            ("Bi", 1): ("#66bb6a", "-", "Bi $p$"),
            ("S", 0): ("#6d4c41", "-", "S $s$"),
            ("S", 1): ("#c49a6c", "-", "S $p$"),
        }
        total = None
        for elem, orbitals in pdos.items():
            for am, Wm in orbitals.items():
                dos = broaden(Ed, Wm, kw2, grid, args.sigma)
                total = dos if total is None else total + dos
                c, ls, lab = styles.get((elem, am), ("#888888", "-", f"{elem} am={am}"))
                ax2.plot(dos, grid, color=c, lw=0.9, ls=ls, label=lab)
                ax2.fill_betweenx(grid, 0, dos, color=c, alpha=0.12, lw=0)
        if total is not None:
            ax2.plot(total, grid, color="k", lw=1.0, label="Total")
            ax2.fill_betweenx(grid, 0, total, color="k", alpha=0.06, lw=0)
        ax2.axhline(0, color="gray", lw=0.6, ls="--", zorder=0)
        ax2.set_xlabel("DOS (states/eV)")
        ax2.set_xlim(-0.02 * ax2.get_xlim()[1], None)
        ax2.legend(fontsize=7, frameon=False, loc="upper right")
        ax2.yaxis.set_minor_locator(AutoMinorLocator(2))

    fig.tight_layout()
    out_base = Path(args.out)
    formats = [f.strip().lstrip(".") for f in args.formats.split(",") if f.strip()]
    for fmt in formats:
        out_path = out_base.with_suffix(f".{fmt}")
        fig.savefig(out_path, dpi=args.dpi, bbox_inches="tight", facecolor="white")
        print(f"[出图] {out_path}")
    # SVG 为矢量可编辑（Inkscape/AI/PPT 可打开无损编辑）
    svg_path = out_base.with_suffix(".svg")
    if svg_path.exists():
        print(f"[可编辑] {svg_path} (矢量，可用 Inkscape/Illustrator/PowerPoint 编辑)")

    # 关键数值
    gap = E[nocc:].min() - E[:nocc].max()
    vbm_k = np.unravel_index(np.argmax(E[:nocc]), E[:nocc].shape)
    cbm_k = np.unravel_index(np.argmin(E[nocc:]), E[nocc:].shape)
    print(f"[带隙] {gap:.3f} eV   VBM@k{vbm_k[1]}  CBM@k{cbm_k[1]}"
          f"  -> {'直接' if vbm_k[1] == cbm_k[1] else '间接'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
