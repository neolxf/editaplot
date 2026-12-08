# 催化 / 材料科研绘图图库总览与 SOP

> 基于 Origin 2024 + EditaPlot 引擎，面向光催化 / 电催化 / 半导体材料研究。
> 目标：从原始数据到**可编辑 Origin 工程文件（opju）**的标准化出图流程，输出简约、配色高端、可直接投稿的科研图。

---

## 一、图库分类总表

### A. DFT 理论计算类（本次新增，`family: dft`）

| 模板 ID | 图名 | 输入 | 关键视觉 | 配色 |
|---|---|---|---|---|
| `band_structure` | 能带结构 | `.bands`+`.cell`（或宽表） | 费米能对齐 Y=0，高对称点竖线，无图例 | `dft_bands`（深蓝单色系） |
| `dos_pdos` | 态密度/分波态密度 | `.pdos_bin`+`.bands`（或宽表） | 能量对齐费米能，分元素/轨道堆叠，有图例 | `dft_dos`（元素区分） |
| `reaction_profile` | 反应自由能路径 | 相对能量宽表 | 反应坐标-能量阶梯，多路径对比，能垒标注 | `dft_energy`（路径区分） |

### B. 实验表征类（已有 45 个模板，催化/材料相关）

| 表征 | 模板 ID | 典型输入 | 说明 |
|---|---|---|---|
| XRD 衍射 | `xrd` | 2θ / 强度，或 GSAS-II 精修 CSV | 支持普通扫描 + Rietveld 精修 |
| XAS 吸收谱 | `xas` | 能量 / 吸收系数 | XANES/EXAFS |
| XPS | `xps` / `xps_adaptive` / `xps_c1s_fit` / `xps_compare` | 结合能 / 强度 | 含 C 1s 分峰拟合、多谱对比 |
| UV–Vis | `uv_vis` | 波长 / 吸光度，含 Tauc | 带隙 Tauc 插图 |
| PL 荧光 | `pl` | 波长 / 强度，或时间 / 强度 | 稳态 + TRPL 寿命 |
| FTIR 红外 | `ftir` | 波数 / 透过率 | 官能团鉴定 |
| NMR | `nmr` | 化学位移 / 强度 | 结构鉴定 |
| EIS 阻抗 | `eis` | Z'/Z'' 或 频率/|Z|/相位 | Nyquist + Bode |
| LSV | `lsv` | 电位 / 电流密度 | 过电位、起始电位 |
| CV | `cv` | 电位 / 电流 | 循环伏安 |
| DSC 热分析 | `dsc` | 温度 / 热流 | 相变、结晶 |

> 待补：Raman 拉曼、TGA 热重、BET 吸附等温线、莫特-肖特基、光电流响应。

---

## 二、从原始数据到出图的标准流程（SOP）

### 通用五步

```
原始文件 → 预处理/转换 → 语义理解 → 冻结方案 → Origin 渲染出 opju
```

| 步骤 | 命令 | 产出 |
|---|---|---|
| 1. 转换原始数据 | `castep_to_table.py bands/dos` | 标准宽表 CSV |
| 2. 语义理解 | `editaplot understand <csv> --template-id <id>` | understanding.json |
| 3. 冻结方案 | `editaplot plan <csv> --template-id <id> --semantic-confirmation-json ...` | plan.json |
| 4. 渲染出图 | `editaplot render <plan.json> --output-dir <dir>` | opju + png + pdf + tif |
| 5. 验证 | `editaplot verify` | origin_verify_report.json |

### DFT 能带图完整示例

```bash
# 1. CASTEP 原始输出 → 宽表（费米能对齐 + k 路径距离）
python scripts/castep_to_table.py bands \
    --bands Bi2S3_BS.bands --cell Bi2S3_BS.cell \
    --out Bi2S3_bands.csv

# 2. 语义理解
editaplot.cmd understand Bi2S3_bands.csv \
    --template-id band_structure \
    --output band_understanding.json

# 3. 冻结方案（confirmation 从 understand 输出提取）
editaplot.cmd plan Bi2S3_bands.csv \
    --template-id band_structure \
    --claim "绘制 Bi2S3 体相能带结构" \
    --semantic-confirmation-json band_confirmation.json \
    --output band_plan.json

# 4. 渲染（--close-origin 避免实例残留）
editaplot.cmd render band_plan.json \
    --output-dir ./render_band --close-origin
```

### DFT DOS 示例

```bash
python scripts/castep_to_table.py dos \
    --pdos Bi2S3_DOS.pdos_bin --dos-bands Bi2S3_DOS.bands \
    --out Bi2S3_dos.csv
# 之后 understand → plan → render（template-id = dos_pdos）
```

---

## 三、配色选用规则

### 内置 DFT 配色（本次新增）

| 配色 ID | 用途 | 特点 |
|---|---|---|
| `dft_bands` | 能带结构 | 深蓝单色系明度阶梯，低饱和，色盲友好 |
| `dft_dos` | DOS/PDOS | 色相拉开（红橙黄绿蓝紫），区分元素/轨道 |
| `dft_energy` | 反应路径 | 深蓝+红橙绿蓝紫，区分路径 |
| `cvd_safe` | 色盲兜底 | Okabe-Ito 色盲友好 6 色，投稿稳妥 |

### 选用原则

1. **能带图**：单色系（`dft_bands`），不按能带编号上色——能带是连续族。
2. **DOS/PDOS**：分元素/轨道配色（`dft_dos`），保留图例。
3. **反应路径**：分路径配色（`dft_energy`），每路径一色。
4. **多系列实验谱**：优先 `navy_cyan_gold`（spectra/xrd 专用）或 `deep_sea_gold`（xps 专用）。
5. **色盲审稿**：不确定审稿人时用 `cvd_safe` 兜底。

### 顶刊配色经验

- **低饱和、明度分层**：避免纯饱和原色（糖果色），用莫兰迪灰调 + 明度阶梯。
- **对比度 ≥ 4.5:1**：文字/背景；曲线/背景可略低但需可区分。
- **冗余编码**：颜色 + 线型/标记/图例并用，不只靠颜色区分。
- **Nature/Science 风格**：深蓝、藏青、暗红、墨绿为主，留白充足。

---

## 四、顶刊排版要点

1. **字号层级**：轴标题 20 pt > 刻度 17 pt > 图例 17 pt > 数据线 2.6 pt > 边框 1.8 pt。
2. **无图例边框**：图例默认无边框，位置可 Origin 里微调。
3. **费米能参考线**：能带/DOS 图在 E−E_F=0 处画浅灰虚线（可编辑 opju 里手动加）。
4. **高对称点**：能带图 X 轴高对称点（Γ、X、M、R 等）用竖线 + 符号标注。
5. **可编辑优先**：所有导出都含 opju，用户可以无限微调；png/pdf/tif 只是预览/投稿快照。
6. **不造假**：不自动补造源文件没有的峰、能带、物相、能垒数值。

---

## 五、出版级可编辑格式策略（重要）

> Origin opju 在 10.10 版本有轴标题/图例下划线渲染 bug（见下方坑位），视觉不如 matplotlib 出版级。因此**双轨交付**：

| 格式 | 用途 | 可编辑性 | 效果 |
|---|---|---|---|
| **SVG（首选）** | 出版投稿 + 精细调整 | ✅ 矢量无损，Inkscape/AI/PPT 可编辑文字 | ⭐⭐⭐ 出版级 |
| **PDF** | 投稿快照 / 排版 | ✅ 矢量，Illustrator 可编辑 | ⭐⭐⭐ |
| **PNG** | 预览 / 快速查看 | ❌ 位图 | ⭐⭐⭐ |
| **opju** | Origin 深度编辑 | ✅ Origin 工程文件 | ⭐⭐ 10.10 有下划线 bug |

### 生成出版级 SVG 的命令

```bash
# 能带 + PDOS 双面板（Bi2S3 真实数据）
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
    --data example_hcho.csv --labels "IS,TS,INT,FS" \
    --out reaction --formats svg,pdf,png
```

> SVG 关键设置：`svg.fonttype="none"`（文字保留为可编辑 text 元素）+ `pdf.fonttype=42`（TrueType）。这样在 Inkscape/AI 里能直接改文字、改颜色、改线条。

---

## 六、关键坑位备忘

| 坑 | 说明 | 规避 |
|---|---|---|
| `.bands` 单位 | eigenvalues 是 eV，`e_fermi` 是 Hartree | `castep_to_table.py` 已统一换算 |
| MS 无路径能带 | MS 未设路径时把 SCF 的 `KPOINTS_LIST` 复制进 spectral 块 | 用 `castep_band_audit.py` 体检 |
| pymatgen 长轴 distance bug | 含真空层 slab 沿长轴步长算成 0 | `castep_to_table.py` 自算 kpath_distance |
| Origin 实例残留 | 连续 render 未 `--close-origin` 会阻塞 | 每次 render 加 `--close-origin` |
| pdos_bin 积分 | Mulliken 投影权重直接高斯展宽会放大 10^15 | 需按 (band,k,spin) 平均后再展宽 |
| Origin `\b()` 转义 | 10.10 版本存成字面 `\b(...)` 且重置格式 | 已修复：去掉 `\b()`，bold 用 `set_int`/LT_execute |
| Origin 轴标题下划线 | 10.10 固有渲染 bug，underline/attach/tick/font 均无法消除 | 用 matplotlib SVG 作主力交付（见第五节） |

---

## 七、可复用脚本清单

| 脚本 | 用途 |
|---|---|
| `scripts/castep_to_table.py` | CASTEP `.bands`/`.cell`/`.pdos_bin` → 标准宽表 |
| `scripts/castep_band_audit.py` | 判断某体系能否画能带 + 算带隙 + 展宽污染标记 |
| `scripts/castep_band_pdos.py` | 能带+PDOS 双面板（出版级 SVG/PDF/PNG，矢量可编辑） |
| `scripts/reaction_profile_figure.py` | 反应路径出版级绘图（多路径对比 + 线型冗余编码） |
| `scripts/render_dft_templates.py` | 三个 DFT 模板端到端批量渲染驱动（opju） |

---

## 八、后续迭代方向

1. **高对称点自动标注**：把 cell 的 `BS_KPOINT_PATH` 标签自动绑定到能带图 X 轴。
2. **费米能参考线**：能带/DOS 图自动画 E=0 虚线。
3. **中间体标签**：reaction_profile 支持类别 X 轴（IS/TS/INT/FS 自动绑定）。
4. **补实验表征**：Raman、TGA、BET、莫特-肖特基、光电流模板。
5. **pdos_bin 精确积分**：修正 Mulliken 投影权重的归一化。
