# -*- coding: utf-8 -*-
"""CASTEP raw output -> EditaPlot standard wide-table exporter.

Two sub-commands serve the DFT figure templates in EditaPlot:

    bands   .bands + .cell  -> band-structure wide table (k-path x bands)
    dos     .pdos_bin + .bands -> element/orbital-projected DOS wide table

The exporter only *reads* CASTEP files; it never mutates them.  Output is a
clean CSV whose first column is the shared axis and whose remaining columns
are the plottable series, so it feeds ``editaplot render --template-id ...``
directly.

Units are reconciled here so downstream code does not repeat the eV/Hartree
pitfall: ``.bands`` eigenvalues are eV, ``.bands`` e_fermi is Hartree, and
``.castep_bin``/``.pdos_bin`` values are Hartree.
"""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

import numpy as np

HA_TO_EV = 27.211386245988


# --------------------------------------------------------------------------- #
# shared helpers
# --------------------------------------------------------------------------- #
def _read_cell_lattice(cell_path: Path) -> np.ndarray:
    """Return the real-space lattice (rows = lattice vectors) from a .cell."""
    text = cell_path.read_text(encoding="utf-8", errors="ignore")
    match = re.search(
        r"%BLOCK\s+LATTICE_CART.*?%ENDBLOCK\s+LATTICE_CART", text, re.S | re.I
    )
    if not match:
        raise ValueError(f"{cell_path.name}: no LATTICE_CART block")
    vectors: list[list[float]] = []
    for line in match.group(0).splitlines():
        parts = line.split()
        if len(parts) == 3:
            try:
                vectors.append([float(part) for part in parts])
            except ValueError:
                continue
    if len(vectors) != 3:
        raise ValueError(f"{cell_path.name}: expected 3 lattice vectors, got {len(vectors)}")
    return np.array(vectors)


def _kpath_distance(kfrac: np.ndarray, lattice: np.ndarray) -> np.ndarray:
    """Cumulative Cartesian distance along a k-point path (A^-1)."""
    reciprocal = np.linalg.inv(lattice).T * 2.0 * np.pi
    kcart = kfrac @ reciprocal.T
    step = np.linalg.norm(np.diff(kcart, axis=0), axis=1)
    return np.concatenate([[0.0], np.cumsum(step)])


def _read_bands_header(path: Path) -> dict:
    header: dict = {}
    with path.open("r", errors="ignore") as handle:
        for _ in range(20):
            line = handle.readline()
            if not line:
                break
            low = line.lower()
            if low.startswith("number of k-points"):
                header["nk"] = int(line.split()[-1])
            elif low.startswith("number of eigenvalues"):
                header["nb"] = int(line.split()[-1])
            elif low.startswith("number of electrons"):
                header["ne"] = float(line.split()[-1])
            elif low.startswith("number of spin"):
                header["nspin"] = int(line.split()[-1])
            elif low.startswith("fermi energy"):
                header["efermi"] = float(line.split()[-1])
    return header


def _read_bands_table(path: Path, header: dict) -> tuple[np.ndarray, np.ndarray]:
    """Return (kfrac (nk,3), E_eV (nb,nk)) from a .bands file.

    Layout (CASTEP ``.bands``):
      header lines (k-points / spin / electrons / eigenvalues / Fermi / unit cell)
      per k-point: ``K-point  N  kx  ky  kz  weight`` then ``Spin component N``
      then one eigenvalue per line for ``nb`` bands.
    Eigenvalues are already in eV; ``Fermi energy`` is in Hartree.
    """
    nk = header["nk"]
    nb = header["nb"]
    kfrac: list[list[float]] = []
    eig_rows: list[list[float]] = []
    with path.open("r", errors="ignore") as handle:
        current_eig: list[float] = []
        for line in handle:
            stripped = line.strip()
            low = stripped.lower()
            if not stripped:
                continue
            if low.startswith("k-point"):
                parts = stripped.split()
                # parts = ["K-point", N, kx, ky, kz, weight]
                if len(parts) >= 6:
                    kfrac.append([float(parts[2]), float(parts[3]), float(parts[4])])
                continue
            if low.startswith("spin component"):
                if current_eig:
                    eig_rows.append(current_eig)
                current_eig = []
                continue
            if low.startswith(("#", "number", "fermi", "unit cell")):
                continue
            # eigenvalue line (single float)
            try:
                value = float(stripped)
            except ValueError:
                continue
            current_eig.append(value)
        if current_eig:
            eig_rows.append(current_eig)

    kfrac_arr = np.array(kfrac[:nk], dtype=float)
    eig_arr = np.array(eig_rows[:nk], dtype=float)  # (nk, nb)
    if eig_arr.shape[1] > nb:
        eig_arr = eig_arr[:, :nb]
    E = eig_arr.T  # (nb, nk)
    return kfrac_arr, E


def _fermi_ev(header: dict) -> float:
    return float(header.get("efermi", 0.0)) * 2.0 * HA_TO_EV


# --------------------------------------------------------------------------- #
# bands sub-command
# --------------------------------------------------------------------------- #
def export_bands(bands_path: Path, cell_path: Path, out: Path, *, erange=(-8.0, 8.0)) -> None:
    header = _read_bands_header(bands_path)
    kfrac, E = _read_bands_table(bands_path, header)
    lattice = _read_cell_lattice(cell_path)
    dist = _kpath_distance(kfrac, lattice)
    ef = _fermi_ev(header)
    E_shift = E - ef
    keep = [
        index
        for index in range(E_shift.shape[0])
        if E_shift[index].min() < erange[1] and E_shift[index].max() > erange[0]
    ]
    keep = keep[:24]
    rows = [["k-path"] + [f"band{index + 1}" for index in range(len(keep))]]
    for j in range(len(dist)):
        rows.append([f"{dist[j]:.6f}"] + [f"{E_shift[index, j]:.6f}" for index in keep])
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerows(rows)
    print(f"bands: {len(rows) - 1} k-points x {len(keep)} bands -> {out}")
    print(f"  E_F = {ef:.4f} eV (subtracted), k range {dist[0]:.4f}..{dist[-1]:.4f} A^-1")


# --------------------------------------------------------------------------- #
# dos sub-command
# --------------------------------------------------------------------------- #
_SPECIES_NAME = {1: "Bi", 2: "S", 3: "O", 4: "Ti", 5: "Zn", 6: "Mo", 7: "C", 8: "N", 9: "H"}
_AM_NAME = {0: "s", 1: "p", 2: "d", 3: "f"}


def export_dos(
    pdos_path: Path,
    dos_bands_path: Path,
    out: Path,
    *,
    sigma_ev: float = 0.15,
    erange=(-8.0, 8.0),
    npoints: int = 600,
) -> None:
    from castepxbin import read_pdos_bin

    data = read_pdos_bin(str(pdos_path))
    species = np.asarray(data["species"], dtype=int)
    am = np.asarray(data["am_channel"], dtype=int)
    weights = np.asarray(data["pdos_weights"], dtype=float)  # (norb, nb, nk, nspin)
    header = _read_bands_header(dos_bands_path)
    _, E = _read_bands_table(dos_bands_path, header)  # (nb, nk) eV
    ef = _fermi_ev(header)
    E_shift = E - ef

    norb, nb, nk, nspin = weights.shape
    grid = np.linspace(erange[0], erange[1], npoints)
    series: dict[str, np.ndarray] = {}
    for orb in range(norb):
        name = f"{_SPECIES_NAME.get(species[orb], 'X'+str(species[orb]))} {_AM_NAME.get(am[orb], str(am[orb]))}"
        # sum over bands, average over k-points and spins
        contrib = weights[orb, :, :, :].mean(axis=(1, 2))  # (nb,) per-band mean
        series.setdefault(name, np.zeros_like(grid))
        for b in range(nb):
            e = E_shift[b, 0] if E_shift.shape[1] == 1 else E_shift[b, :].mean()
            if e < erange[0] or e > erange[1]:
                continue
            series[name] += contrib[b] * np.exp(-0.5 * ((grid - e) / sigma_ev) ** 2)
        series[name] /= sigma_ev * np.sqrt(2.0 * np.pi)

    rows = [["E-E_F"] + list(series.keys())]
    for j in range(npoints):
        rows.append([f"{grid[j]:.4f}"] + [f"{series[name][j]:.6f}" for name in series])
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerows(rows)
    print(f"dos: {npoints} points x {len(series)} projections -> {out}")
    print(f"  E_F = {ef:.4f} eV, sigma = {sigma_ev} eV, series = {list(series.keys())}")


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main() -> int:
    parser = argparse.ArgumentParser(description="CASTEP output -> EditaPlot wide table")
    sub = parser.add_subparsers(dest="command", required=True)

    bands = sub.add_parser("bands", help=".bands + .cell -> band-structure wide table")
    bands.add_argument("--bands", required=True, type=Path)
    bands.add_argument("--cell", required=True, type=Path)
    bands.add_argument("--out", required=True, type=Path)
    bands.add_argument("--erange", type=float, nargs=2, default=(-8.0, 8.0))

    dos = sub.add_parser("dos", help=".pdos_bin + .bands -> projected DOS wide table")
    dos.add_argument("--pdos", required=True, type=Path)
    dos.add_argument("--dos-bands", required=True, type=Path)
    dos.add_argument("--out", required=True, type=Path)
    dos.add_argument("--sigma", type=float, default=0.15)
    dos.add_argument("--erange", type=float, nargs=2, default=(-8.0, 8.0))

    args = parser.parse_args()
    if args.command == "bands":
        export_bands(args.bands, args.cell, args.out, erange=tuple(args.erange))
    else:
        export_dos(args.pdos, args.dos_bands, args.out, sigma_ev=args.sigma, erange=tuple(args.erange))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
