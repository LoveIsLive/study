# 阶段 5(GeoGebra):验证与复核

> 目标是 GeoGebra 时读这份,**代替** [05-render-and-review.md](05-render-and-review.md)。
> 提炼自平台的 `GeoGebraRenderService`(无头浏览器重放、几何导出、验证报告)、`RenderNode`(GeoGebra 分支)、`SceneEvaluationNode`(GeoGebra 的版面判定)、`SceneEvaluationPrompts`(GeoGebra 的版面修复规则)、`RenderFixPrompts`(GeoGebra 部分)、`CodeFixAcceptanceValidator`、`ErrorSummarizer`(GeoGebra 的环境错误)。"已实测"是在本机用真实 GeoGebra 小程序验证过的。
> 产物格式见 [../formats/render-result.md](../formats/render-result.md) 末尾的 GeoGebra 一节;检查清单见 [../checklists/render-geogebra.md](../checklists/render-geogebra.md)。

## 这个阶段要解决什么

GeoGebra 没有"渲染出一个视频"这回事。这个阶段做三件事:

1. **验证**:在真实的 GeoGebra 小程序里**按顺序重放**脚本的每条命令,看有没有失败。
2. **产出预览页**:一份自包含的 HTML(`07_geogebra_preview.html`),用户在浏览器里打开就是**交互图形**(拖点、点场景按钮)。**这个 HTML 就是最终产物**,相当于 Manim 的 mp4。
3. **版面复核**:检查初始视图里有没有越界、挤成一团。

**两个和 Manim 本质不同的地方:**

- "成功" = **每一条命令都成功了**,没有别的。平台里 `allSuccessful` 要求完成、无错误、失败命令数为 0、成功数等于总数。
- 最终产物**需要联网才能看**:预览页每次打开都从 `https://www.geogebra.org/apps/deployggb.js` 加载小程序。本机的缓存只服务于验证,不会跟着 HTML 走。**交付时告诉用户这一点。**

## 你有的工具

| 工具 | 做什么 | 什么时候用 |
| --- | --- | --- |
| `scripts/mv_env.py --geogebra` | 检查 playwright、浏览器、小程序缓存、网络 | 第一次验证前;失败怀疑环境时 |
| `scripts/mv_ggb_render.py` | 重放一次,产出预览页、逐命令报告、几何报告、PNG、对象清单 | 每次想看结果时 |
| `scripts/mv_eval.py` | 读几何报告,给出越界/重叠摘要(自动识别 GeoGebra 报告) | 重放成功之后 |

都**只报告,不做决定**。

### mv_env.py --geogebra

```
python scripts/mv_env.py --geogebra            # 人读
python scripts/mv_env.py --geogebra --json
python scripts/mv_env.py --geogebra --deep     # 真的重放一个小脚本
```

必需的:`python >= 3.11`、`playwright`(`python -m pip install playwright`)、一个**能启动的浏览器**(Playwright 自带的 Chromium、本机 Chrome 或 Edge)。可选的:小程序缓存(第一次运行自动下载约 8.6 MB)、能访问 `www.geogebra.org`。

**环境不可用时,停下来问用户**,不要自己换办法。

### mv_ggb_render.py

```
python scripts/mv_ggb_render.py figure.ggb --out runs/attempt-1
python scripts/mv_ggb_render.py figure.ggb --out runs/attempt-2 --no-png --no-geometry   # 只想快速看命令成败
python scripts/mv_ggb_render.py figure.ggb --out DIR --browser-path "C:/.../chrome.exe"
```

它做的:

- 剥掉注释,**保留 `# @scene` 指令**;逐条重放,逻辑和平台**同一份代码**(平台的重放脚本原样提取);
- `SetColor`、`SetCaption`、`SetFixed` 等脚本命令通过小程序 API 应用(平台就是这么做的);
- 产出文件(都在 `--out` 下):`07_geogebra_preview.html`(**交付物**)、`07_geogebra_validation.json`(逐命令成败、创建了哪些对象)、`07_geogebra_geometry.json`(几何,给 `mv_eval.py`)、`07_geogebra_objects.json`(最终对象清单,含 `draggable`)、`07_geogebra_scene_<id>.png`(每个场景的初始视图截图;没有场景指令则是 `07_geogebra_view.png`)、`render_report.json`;
- 退出码:0 全部成功,1 有失败,2 用法错误。

报告里的主要字段:`success`、`error_type`(`code` / `environment`)、`error`(逐条列出失败的命令)、`failed`、`final_objects`、**`draggable`**(真的能拖的对象)、`fixed_points`、`static`(平台静态规则的发现)、`warnings`、`png_paths`、`preview_path`。

#### 它不能替你做的

- **不改你的脚本。**不重试。不判断下一步。
- 第一版**只验证 2D 图形视图**。3D 视图没有验证过。

## 怎么读报告

### `success: false`

先看 `error_type`:

- **`environment`**:浏览器起不来、小程序没加载出来、超时、断网。**改脚本没有用。**停下告诉用户缺什么。平台的环境错误模式也是这几类:`failed to launch chromium`、`did not become ready within`、`install chromium`、`configured browser executable does not exist`、`output directory is unavailable`、`page.timed out`。
- **`code`**:`error` 里列出了每条失败的命令及行号,例如 `Command 4 returned false: t = Triangle(A, B, C)`。**命令返回 false 的原因通常是:**
  - 命令不存在或写法不对(`Triangle`、`Rectangle`、`PointOn`、猜出来的重载);
  - 依赖的对象不存在(拼写错误、创建顺序不对);
  - 参数个数或类型不对(`Circle(A)`);
  - 样式命令的参数不合法。

### 提示:"所有命令成功"不等于"画对了"

重放只看每条命令有没有返回成功。下面这些情况命令仍然会返回成功,但结果可能不对,需要自己留意:

| 情况 | 可能的现象 | 怎么发现 |
| --- | --- | --- |
| `Set...` 命令指向不存在的对象(拼错名字、对象已被覆盖) | `SetColor(Typo, "#FF0000")` 返回成功,什么也没发生 | 报告 `warnings`:"这条命令的目标在脚本跑完后不存在" |
| 名字被覆盖 | `Polygon` 自动建的边 `a`/`b`/`c` 被后面的 `c = Circle(...)` 覆盖,多边形整个消失 | 同上:后面对 `tri` 的 `Set...` 目标不存在 |
| 点拖不动 | `Point({x, y})` 不可拖;`Point(path, 0.3)` 固定;`SetFixed(true)` | 报告 `draggable` / `fixed_points`:分镜要求可拖的点不在 `draggable` 里 |
| 窗口宽高比和画布差得远 | 圆可能显得像椭圆 | 报告 `warnings`,以及看截图 |
| 没有 `SetCoordSystem` | 平台按默认 (-7, 7, -4, 4) 评估,真实视图不一定是这个窗口 | 报告 `warnings` |
| 全角标点、一行多条命令 | GeoGebra 本身能接受,但平台的静态规则把它当渲染阻断项 | 报告 `static.blockers` |
| 不在白名单里的命令 | 可能被 GeoGebra 接受,也可能失败 | 报告 `static.warnings`(平台只当警告) |

`static.blockers` 不为空时,平台会在重放之前就拒绝这份脚本、直接送去修复,你也先修掉再继续。

### 看图

`png_paths` 里的截图是**最直接的验证**:几何报告里文字和多边形没有位置数据(见下),这两类元素有没有压线、跑出视图、位置对不对,只能看图判断。**能看图就看。**

## 版面复核:几何报告的局限

```
python scripts/mv_eval.py runs/attempt-1/07_geogebra_geometry.json
```

`mv_eval.py` 会按 `report_type` 自动识别 GeoGebra 报告,用同一套规则和阈值(越界、文字重叠、画面过空)。GeoGebra 的特殊处理和平台一致:**视图窗口取自脚本里的 `SetCoordSystem`**,而不是报告里的默认值。

### 提示:几何报告里文字和多边形没有位置数据

平台的几何导出对不同元素取的数据不同:

- **点、线段、圆**:有包围盒,会被检查越界和重叠。
- **文字**(`Text`):导出脚本调用 `getXcoord` 取锚点,但 GeoGebra 对文字会抛异常,所以报告里文字**没有位置、没有包围盒**。
- **多边形**(`Polygon`):没有包围盒(它自动建的边是线段,有)。

平台的评估对没有包围盒的元素直接跳过,所以**文字压文字、文字压几何、文字或多边形跑出视图,评估看不到**,"通过"不代表这些没问题。

可以这样补上:

- `mv_eval.py` 遇到这种情况会在 `Notes` 里写"N 个可见元素在报告里没有包围盒,没有被检查",看到就**用截图自己核对那些元素**。
- 文字的位置是你在脚本里写的锚点:可以自己对照脚本核对它是否在 `SetCoordSystem` 窗口内,并预留宽度(一个汉字大约 0.3 到 0.4 个坐标单位)。
- 需要时也可以直接读报告:`mv_eval.py REPORT --element 名字` 看某个元素的原始数据。

### 提示:无限的 `Line` / `Ray` 可能被判成越界

GeoGebra 的直线和射线是无限的。导出脚本为它们算一个"可见线段",而评估的越界检查按这个线段的包围盒判断:

- **`Line`**:导出的线段参数范围约 ±1000(在 x∈[-7.1, 7.1] 的视图里,端点在 x≈±4000),所以完全在视图内的 `Line(A, B)` 也会被判 `OFFSCREEN`,越界量是几千个单位。
- **`Ray`**:只裁到视图边缘再加 0.05 的线边距,所以会判成越界 0.05。
- **`Segment`**:有两个端点,不受影响。

用平台真实的 `SceneEvaluationNode` 和 `mv_eval.py` 对同一份报告都跑过,结果一致。`mv_eval.py` 对这类问题会写明"这是无限线/射线",并标 `likely_false_positive`。

遇到时可以这样处理:

- 先判断它是不是真的有问题:一条本来就该无限的线(几何题里的"直线 l"、对称轴、切线)一定会"越界",这不是版面问题。
- 想让它不触发,可以**试试**把它写成有端点的 `Segment(A, B)`(前提是分镜允许它有端点)。
- 不要为了消掉它去缩小或移动一个正确的构造;保留并在汇报里告诉用户有这条判定即可。
- 平台自己会把它送去"版面修复",如果你发现修复在改一条本来正确的无限线,可以停下来。

### 其他要点

- 元素的包围盒用的是**世界坐标**(报告里 `element_bounds_space: "world"`)。
- 点的包围盒是以点为中心、半径 0.15 的方块;线是两端加 0.05 的边;直线和射线会被**裁剪到视图窗口**再算。
- 每个**场景指令**产生一个采样(`sample_role: scene_final`),里面只含该场景**可见**的元素;没有场景指令则只有一个采样 `geogebra-initial`。
- `mv_eval.py` 对 GeoGebra 报告不会提 Manim 的"过期 `arc_center`"问题(GeoGebra 没有这个概念)。

## 修复

### 渲染(命令)失败的修复

沿用阶段 5 Manim 的原则,换成 GeoGebra 的语境:

- **先修最早的那个原因**,再检查结构相似的其他命令。后面命令的失败常是前面对象没建出来的连锁反应。
- **审视整份脚本**:构造顺序、改名后的标识符、依赖命令、场景可见性指令、视图可读性、辅助对象是否杂乱。
- 最小必要改动,返回**完整脚本**。
- 用白名单里的命令;不确定就简化,或照脚本里已有的写法。
- **保住交互性**(最重要):
  - 对分镜要求可动的对象,**不要为了让某条命令不报错而把它改成静态/依赖构造**。
  - 直接可拖的受约束点必须保持 `Point(path)` 或 `PointIn(region)`。
  - 某个 `SetValue(...)` 对直接可拖的路径点失败时,**删掉或重写那条定位命令**,不要把点改成不能拖。
  - 不要把 `Point(path, 数值常量)` 当作修复手段;`Point(path, 滑块)` 是滑块驱动,只有分镜明确要滑块且滑块可见可用才用。
  - 不要对分镜说应该可拖的对象 `SetFixed(对象, true)`。
- **保住场景指令**:改名或新增对象后,要同步更新 `# @scene` 里的 `show` / `hide`,让它们仍然引用最终的对象名。
- 保住中文可见文字,命令名用英文。
- 平台**会拒绝**的修复结果:有渲染阻断项;场景指令被删或**顺序变了**;大幅缩水(非空行不到 20% 且命令不到 25%)。

### 版面修复

来自平台的 `SceneEvaluationPrompts`(GeoGebra):

- **初始视图的可读性是强制的**:越界、过空、挤成一团、文字压文字、文字压几何,**不能靠用户缩放来解决**。
- **越界**(先排除上面说的无限线/射线):**先加宽 `SetCoordSystem(x_min, x_max, y_min, y_max)` 的范围**,让已有的构造完整可见。只有加宽后画面会稀疏、挤成一团时,才移动或缩放构造。注意**加宽时保持窗口宽高比接近 1.78**(见 04g),否则圆会变形。
- **重叠**:通过重新摆放标签、调整坐标间距、`SetCaption` / `ShowLabel` 调整来解决。
- 推导出的点(交点、反射点、中点、垂足、角标记)**不要把报告里的坐标抄成固定值**:改上游对象、整个受约束的构造、视图,或原生构造命令,让依赖仍然成立。
- 修正你发现的**几何附着语义错误**,尤其是角标记扫过了错误的扇形。
- 优先用:`SetCoordSystem`、`SetCaption`、`ShowLabel`、`SetLabelMode`、`SetPointSize`、`SetLineThickness`、`SetColor`、`SetVisibleInView`、`SetFixed`,以及脚本里已有的命令。**不要发明新命令、猜重载、大改写。**
  - 注意:平台的版面修复提示词里列了 `SetLabelStyle`,但命令白名单里没有它。**以白名单为准**,用 `SetLabelMode`;写了 `SetLabelStyle` 会被静态检查报成未文档化的命令。
- 审视**整份脚本**里类似的版面问题。

### 预算

平台:命令失败的修复最多 **10 次**;版面修复最多 **5 次**。用完后仍有问题:保留已成功重放的预览页,把剩余问题记成警告。和 Manim 一样,这是平台的安全阀,不是你的规则。

## 交付

写 `05-render-result.json`(见 [../formats/render-result.md](../formats/render-result.md) 的 GeoGebra 一节)。把 `07_geogebra_preview.html` 复制进 `final/`(命名按你习惯)。改过脚本要同步回 `figure.ggb` 和 `04-code-result.json`。

**告诉用户:**

- 预览页的本地路径,以及**打开它需要联网**。
- 有哪些点**可以拖动**(`draggable`),哪些固定。
- 每个场景的截图路径(或直接贴图)。
- **剩余的问题**:没修掉的版面问题、**几何报告看不到的文字和多边形**(你是否用截图核对过)、没有实现的交互。
- 修了几轮、修了什么。

## 你也可以不走这条路

- 用户只想快速看一眼:重放成功就把预览页给他,说明没做版面复核。
- 版面问题源于分镜(一个场景塞了十几个对象):回阶段 3 改分镜。
- 分镜要一个"可自由拖动的点"而没有合规写法:回去和用户商量,见 04g 的"点怎么写"。

## 常见错误

- 把"所有命令都成功"当成"画对了",没有看截图。
- 对分镜要求可拖的点,用 `Point({x, y})` 或 `Point(path, 0.3)`,没有用 `draggable` 核对。
- 用 `Polygon` 之后又用 `a` / `b` / `c` 给自己的对象起名,覆盖了边。
- 为了让命令不报错,把可拖动的点改成固定点。
- 加宽窗口来修越界,却让宽高比偏离 1.78,圆变成椭圆。
- 把无限 `Line` / `Ray` 被判越界当成真问题,去缩小一个正确的构造。
- 信任几何评估对文字的"通过",而报告里文字没有位置数据。
- 忘了告诉用户预览页需要联网。
- 修复后没有重新验证。
