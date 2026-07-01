# DEVLOG — team4 程序化体量 · 迭代全过程 / Development Log

> 用 Claude Code + Rhino-MCP 生成本工具的完整过程、关键决策与踩坑。
> 图见 [`versions/v1/`](versions/v1/)。

## 阶段顺序 / Stages

### 0. 定位 team4（关键踩坑）
- 图层字母 ≠ team 编号。最初误以为 `site D`=team4，**实测各 site 父图层 TextDot 标签**才发现：
  `site A`=**team 4**、`site B`=team2、`site C`=team3、`site D`=team1。
- 结论：team4 = 图层 **`site A`**（楔形，尖点朝东、南缘贴老城）。

### 1. 边界 / Boundary → `versions/v1/boundary_offset.png`（洋红）
- team4 由 **50 个小地块**拼成，无单一外框 → 对 `site A::region` 的 50 条闭合线做**布尔并集** → 单一外轮廓。
- 面积 138,945㎡，周长 1799m，无空洞。

### 2. 退线 / Inward offset → `versions/v1/boundary_offset.png`（青）
- 边界向内偏移 **8m**，按面积自动判方向 → 可建范围 124,793㎡（保留 89.8%），无自交。

### 3. SDF 距离场 / Signed-distance field → `versions/v1/sdf_field.png`
- **不用四角双线性 grid morph**（尖角失真）。改对可建范围采样 SDF（正=内、负=外）。
- 129×63 网格，最深 131.7m；红脊=中轴、蓝=贴边。
- 附带主轴(PCA)、按 u 分箱的横向中线/半宽，用于类型逻辑（纵向 un、横向 s_rel）。

### 4. 四种体量原型 / Four prototypes → `versions/v1/types_contact.png` + `type{A,B,C,D}_persp.png`
- 每类型 = `min(SDF, 空腔函数)` 标量场 → **mesh-plane 抽零等值线** → 挤出。
- 迭代过程：
  - a. 锯齿轮廓 → **Douglas-Peucker 化简**，得清爽多边形。
  - b. band 挤出成开壳(能看穿) → 改**布尔法闭合实体**（外环挤出减洞口）。
  - c. 关闭曲面等参线(WireDensity=-1) + 强制 Shaded，视觉干净。
  - d. 类型 A 最初成闭环(和 B 撞车) → 改为**沿两长边两条独立细板、两端切断**，与 B(闭环内院)明确区分。

### 5. 过渡逻辑 / Transition → `versions/v1/transition.png` + `transition.gif`
- `transition 0→1` 沿"尖点→外缘"轴线推移类型前沿，标量场逐点线性混合 → **一个连续体量家族**（非拼贴）。
- t=0.15/0.5/0.85 三联 + 循环 GIF 证明连续、可见变化。

### 6. 高度 / Height
- **SDF 驱动渐变**：深处/中心高(HMAX≈66m)、贴边/尖点低(HMIN≈9m)，`N_TERRACE` 层退台。

### 7. 分层 bake + 验收 / Bake & QA → `versions/v1/context.png`
- 各类型 + 过渡 bake 到 `team4_typeA/B/C/D`、`team4_transition`；语境图确认落位正确、其他 team 未动。
- 一次 all：**35 实体，全闭合，invalid=0，空/退化=0**。
- `RATIO` 0.5/0.5 内凹 vs 0.2/0.75 趋近实心（`versions/v1/ratio.png`）。
- **换边界复用**：椭圆边界跑通 4 类型（`versions/v1/reuse_ellipse.png`）。

## 关键决策 / Key decisions
| 决策 | 原因 |
|---|---|
| SDF 而非 grid morph | 楔形收拢到尖点，双线性四角映射在尖角严重失真 |
| 标量场 + 等值线 + 挤出 | 类型可用 `min/max` 组合成场，天然支持连续混合(过渡) |
| 布尔法闭合实体 | 带洞(内院)也能得到闭合 solid，便于后续布尔/出图 |
| Douglas-Peucker 化简 | 去网格锯齿，得建筑感的清爽轮廓 |
| 只操作 site A | 多团队共享文件，严格不碰其他 team |

## 踩坑记录 / Pitfalls
- **两文档混淆**：Rhino 同时开了 shanghai_site 与扭转塔，MCP 操作"活动文档"，窗口一切走就打错文档。
  → 修复：每个脚本**按文件名显式绑定 `shanghai_site` 并断言**，不再依赖哪个窗口在前台。
- **clear_layer 漏删**：初版用 `FindByLayer`（只返回可见）→ 被隐藏的旧对象每次 `all` 累积；
  且改用 `GetObjectList` 后边遍历边删（惰性枚举漏删）。→ 修复：先物化成 list、含隐藏/锁定再删。
