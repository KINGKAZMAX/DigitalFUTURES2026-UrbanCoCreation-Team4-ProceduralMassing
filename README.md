# DigitalFUTURES 2026 · Urban Co-Creation · Team 4 · Procedural Massing

> team4（= Rhino 图层 `site A`）楔形基地的**程序化体量生成**工具与方案版本库。
> Procedural building-massing pipeline & design-version archive for the **Team 4** wedge site
> (DigitalFUTURES 2026, Urban Co-Creation studio, Shanghai / Huangpu River).

只生成**体量 / 轮廓**（不做立面、开窗、材质）。只作用于 team4，其他 team 与城市肌理只读、不改动。
Massing/silhouette only. Operates on Team 4 exclusively; other teams and the city context are read-only.

---

## 这是什么 / What it is
输入一条 team4 边界曲线，自动：退线 → **SDF 距离场**（不用四角双线性 morph，避免尖角失真）→ **4 种可切换体量原型** → **类型间连续过渡** → 分层 bake。
Given one site boundary: setback → **signed-distance field** → **4 switchable massing prototypes** → **continuous transition** between them → baked to separate layers.

| 类型 Type | 说明 Description |
|---|---|
| **A** 双板夹缝 / double-slab | 沿两长边两条独立细板 + 中央缝，两端切断 |
| **B** 内院 / courtyard (donut) | 外围体量闭环 + 中心挖空院子 |
| **C** 偏心内院 / eccentric court | 院子偏一侧，不对称进深 |
| **D** L型退台 / L-setback | 挖去外缘一角成 L + 阶梯退台 |
| **T** 过渡 / transition | 沿"尖点→外缘"轴线连续混合 A→D，一个连续体量家族 |

可调参数 `RATIO`（面积比，0.5/0.5→内凹缺口，0.2/0.75→趋近实心）、`TRANSITION`（0→1）、`STAGE`（类型选择）、`SETBACK`、高度等。详见 [`team4_massing.py`](team4_massing.py) 顶部 CONFIG。

---

## 版本索引 / Version Index
每个方案版本 = 一个 git **tag**（`v1`、`v2`…，不可变、有序），对应 [`versions/vN/`](versions/) 目录（冻结脚本 + 参数 + 中英文报告 + 各视角截图/GIF + 模型导出）。
Each design version is an immutable, ordered git **tag**; artifacts live under `versions/vN/`.

| 版本 | tag | 说明 | 状态 | 存档 |
|---|---|---|---|---|
| v1 | `v1` | SDF 基线：4 类型 + 过渡，退线 8m，SDF 渐变高 | 待老师评审 | [versions/v1](versions/v1) · [报告](versions/v1/report_zh.md) · [模型](models/v1) |

> 老师拍板后，选定版本在此标注 ✅；其余版本永久保留以备追溯。

### v1 预览 / Preview

四种体量类型（平面）· 4 massing types
![types](versions/v1/types_contact.png)

类型间连续过渡 · continuous transition (ping-pong)
![transition](versions/v1/transition.gif)

| 落位语境 / in context | SDF 距离场 / field |
|---|---|
| ![context](versions/v1/context.png) | ![sdf](versions/v1/sdf_field.png) |

---

## 目录结构 / Structure
```
team4_massing.py       主流程（在 main 上持续演进 / evolves on main）
DEVLOG.md              迭代过程记录 / development log
versions/vN/           每个方案版本的冻结存档
  ├─ team4_massing.py  该版脚本快照
  ├─ params.json       该版精确参数
  ├─ report_zh.md      中文报告
  ├─ report_en.md      English report
  └─ *.png / *.gif     各视角截图与过程动图
docs/process/          AI 迭代全过程截图（有序）
models/vN/             该版模型导出（OBJ / GLB / 3dm）
```

## 分支 / 版本策略 · Branch & version strategy
- `main` — 工具主线，**每次迭代一个 commit**（`git log` 即完整过程）。
- `vN` tag — 每个给老师看的方案，不可变、按顺序。→ 版本顺序一目了然。
- `scheme/vN-*` 分支 — 需要平行探索某方案时用；定稿后合回 `main` 并打 tag。

## 运行 / Run
Rhino 8 + [rhino-mcp] 或 Rhino 脚本编辑器：
```python
STAGE='all'; RATIO=(0.5,0.5); TRANSITION=0.5
p=r".../team4_massing.py"
exec(compile(open(p).read(), p, 'exec'))
```
换边界复用：改 `SOURCE_REGION_LAYER` 或设 `BOUNDARY_ID=<曲线GUID>`（已用椭圆边界验证）。

---
*Generated with Claude Code (Rhino MCP). 全过程见 [DEVLOG.md](DEVLOG.md).*
