# DOS/PDOS 数据合同

## 宽表格式

- 首列：能量（E−E_F，eV），费米能对齐 0。
- 后续列：每个元素/轨道的 DOS 或 PDOS 值（states/eV）。

## 投影约定

- 每列一个投影（如 `Bi s`、`Bi p`、`S 3p`），列名即图例标签。
- 自旋极化体系：向上/向下分量分列或按正负值约定，需在列名中标注。

## 数据来源

- 原始 CASTEP `.pdos_bin`、`.bands` 只读。
- 推荐先用 `scripts/castep_to_table.py dos` 高斯展宽积分成宽表。
- 所有源列与源文件字节保持不变。
