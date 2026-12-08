# EditaPlot WorkBuddy v1.2.0 使用说明

> 本次更新（v1.1.1 → v1.2.0）：新增**催化/材料 DFT 计算绘图**能力，并支持**出版级矢量 SVG 输出**。

---

## 一、这个包是什么

EditaPlot 是一个把表格数据变成「可编辑 Origin 工程图（OPJU）」的技能。v1.2.0 在原有
45 个光谱/统计/医学模板基础上，新增 **3 个 DFT 计算模板**，并为催化/材料研究补齐了
**出版级矢量 SVG 出图**路径。

本包是**增量包**，需要先有一份完整的 EditaPlot 仓库（见第三节）。

---

## 二、v1.2.0 新增内容

### 1. 三个 DFT 计算模板

| 模板 ID | 图名 | 输入 | 配色 |
|---|---|---|---|
| `band_structure` | 能带结构 | k 路径 × 各能带能量（eV） | `dft_bands`（深蓝单色，无图例） |
| `dos_pdos` | 态密度 / 分波态密度 | E−E_F × 各元素/轨道 DOS | `dft_dos`（元素区分，有图例） |
| `reaction_profile` | 反应自由能路径 | 反应坐标 × 各路径相对能量 | `dft_energy`（路径区分） |

### 2. 四套配色

`dft_bands`（能带深蓝）、`dft_dos`（态密度元素）、`dft_energy`（能量阶梯）、
`cvd_safe`（色盲友好兜底）。

### 3. 出版级矢量 SVG 输出脚本

Origin opju 在 10.10 版本有轴标题下划线渲染缺陷，因此新增 matplotlib 出版级脚本，
输出 **SVG（矢量可编辑）+ PDF + PNG**：

| 脚本 | 用途 |
|---|---|
| `castep_band_pdos.py` | 能带 + PDOS 双面板 / 单能带 |
| `reaction_profile_figure.py` | 反应路径多路径对比 |
| `castep_to_table.py` | CASTEP 原始输出 → 标准宽表 |
| `castep_band_audit.py` | 判断某体系能否画能带 + 算带隙 |
| `render_dft_templates.py` | 三个 DFT 模板的 opju 批量渲染驱动 |

---

## 三、安装 / 应用

### 前置条件

- Windows 10/11 64 位
- Origin 2021–2026（本机实测 Origin 2024 SR1 / 10.10.178）
- Python 3.11/3.12
- 一份完整的 EditaPlot 仓库（GitHub 上游）

### 应用步骤

1. **复制 DFT 模板**：把 `templates/` 下 3 个目录复制到仓库的
   `runtime/templates/`（每个模板 8 个文件：manifest、schema、runner、service、
   visual_contract、data_contract、data_template、example）。

2. **应用核心补丁**：把 `patches/` 下 5 个文件覆盖到仓库对应位置
   （`install.py` 会根据 `MANIFEST.json` 自动完成，含哈希校验）。

3. **复制脚本**：把 `scripts/` 下 5 个脚本复制到你常用的脚本目录。

4. **验证**：
   ```bash
   ./editaplot.cmd catalog   # 应看到 band_structure / dos_pdos / reaction_profile
   ./editaplot.cmd palettes  # 应看到 dft_bands / dft_dos / dft_energy / cvd_safe
   ```

> 一键应用：`python install.py --root <仓库根目录>`，会复制全部文件并校验 sha256。
> 完整目录映射见 `MANIFEST.json`。

---

## 四、使用示例

### 4.1 DFT 能带图（Origin opju 路线）

```bash
# 1. CASTEP 原始输出 → 宽表（自动处理 eV/Hartree 单位 + k 路径距离）
python scripts/castep_to_table.py bands \
    --bands Bi2S3_BS.bands --cell Bi2S3_BS.cell \
    --out Bi2S3_bands.csv

# 2. 语义理解
./editaplot.cmd understand Bi2S3_bands.csv \
    --template-id band_structure --output understanding.json

# 3. 冻结方案（confirmation 从 understanding 输出提取）
./editaplot.cmd plan Bi2S3_bands.csv \
    --template-id band_structure \
    --claim "绘制 Bi2S3 体相能带结构" \
    --semantic-confirmation-json confirmation.json \
    --output plan.json

# 4. 渲染（加 --close-origin 避免 Origin 实例残留）
./editaplot.cmd render plan.json --output-dir ./out --close-origin
```

### 4.2 出版级矢量图（推荐，SVG 可编辑）

```bash
# 能带 + PDOS 双面板
python scripts/castep_band_pdos.py \
    --bands Bi2S3_BS.bands --cell Bi2S3_BS.cell \
    --pdos Bi2S3_DOS.pdos_bin --dos-bands Bi2S3_DOS.bands \
    --out Bi2S3_band_pdos --formats svg,pdf,png

# 单能带（不传 --pdos）
python scripts/castep_band_pdos.py \
    --bands Bi2S3_BS.bands --cell Bi2S3_BS.cell \
    --out Bi2S3_band_only --formats svg,png

# 反应路径
python scripts/reaction_profile_figure.py \
    --data profile.csv --labels "IS,TS,INT,FS" \
    --out reaction --formats svg,pdf,png
```

SVG 文件文字保留为可编辑 `<text>` 元素，可用 **Inkscape / Illustrator / PowerPoint**
打开无损编辑（改文字、改颜色、改线条）。

---

## 五、数据契约

### 能带结构（band_structure）

宽表 CSV，首列 k 路径累积距离，后续列各能带能量（eV，费米能已对齐 Y=0）：

```
k-path,band1,band2,band3,...
0.0000,-3.678,-2.914,-2.150,...
0.0222,-3.671,-2.901,-2.131,...
```

### 态密度（dos_pdos）

宽表 CSV，首列能量（E−E_F，eV），后续列各元素/轨道 DOS（states/eV）：

```
E-E_F,Bi s,Bi p,S s,S p
-6.00,0.010,0.020,0.005,0.012
...
```

### 反应路径（reaction_profile）

宽表 CSV，首列反应坐标（序号），后续列各路径相对能量（eV）：

```
coordinate,Path A,Path B
0,-0.11,-0.76
1,1.57,0.52
2,-1.62,-1.30
3,-1.31,-1.12
```

---

## 六、注意事项

1. **轴标题下划线**：Origin 2024 SR1（10.10.178）的轴标题会带下划线，是版本渲染缺陷，
   无法通过 API 消除。需要出版级图时用 4.2 的 SVG 路线。
2. **不要设置 `EDITAPLOT_PYTHON`**：会让环境检查全部报错。
3. **连续 render 加 `--close-origin`**：否则 Origin 实例残留会导致下次 render 失败
   （`origin_instance_start_failed`）。
4. **`.bands` 单位**：eigenvalues 是 eV，`e_fermi` 是 Hartree；`castep_to_table.py` 已统一。
5. **`.pdos_bin` 积分**：Mulliken 投影权重直接高斯展宽会放大到 10^15，需按
   (band,k,spin) 平均后再展宽。

---

## 七、验证状态

- 三个 DFT 模板均通过 `understand → plan → render → verify`，产出 OPJU + PNG/PDF/TIF。
- 出版级 SVG 用真实 Bi₂S₃ CASTEP 数据验证：能带带隙 1.290 eV（间接，与实验 1.3 eV 吻合），
  PDOS 的 VBM 由 S 3p 主导、CBM 由 Bi 6p 主导。
- 完整 SOP、配色规则、坑位备忘见 `CATALYSIS-FIGURE-SOP.md`。

---

版本：v1.2.0 · 实测环境：Origin 2024 SR1 (10.10.178) / 48 个公开模板 / 51 次运行通过
