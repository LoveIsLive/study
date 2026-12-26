# GeoGebra 代码检查清单

自检用。对应 [../playbooks/04g-geogebra-code-generation.md](../playbooks/04g-geogebra-code-generation.md)。平台分两层:**静态分析**(确定性规则)和**模型评审**(判断性规则)。你没有静态检查脚本(只有 `mv_ggb_render.py` 报告里的 `static` 字段能抓其中的一部分),所以逐项对照。

严重度沿用平台的分级:

- **[阻断]**:平台里静态分析的**渲染阻断项**和模型评审的**强制**规则。**不通过就不要进入验证。**
- **[推荐]**:影响质量和可读性,不阻断,但应该修。
- **[警告]**:平台只当警告。

## A. 静态规则(确定性)

平台的两条**渲染阻断项**,也是修复被拒绝的依据:

- [ ] **[阻断]** 脚本非空,且去掉注释后至少有一条可执行命令。
- [ ] **[阻断]** **没有全角标点**:`，；：。！？（）【】《》“”‘’` 这些字符在脚本里**任何位置**都不行,**包括引号里的中文文字**。
  - 判断:搜这些字符。有就换成半角 `,;:.!?()`。中文汉字本身没问题。
- [ ] **[阻断]** **一行一条命令**,没有分号把多条命令写在一行。
  - 判断:搜 `;`(引号里的也算,平台是对整条命令匹配)。

平台的一条**警告**:

- [ ] **[警告]** 没有白名单之外的命令。判断:对每个 `大写开头(`,在 [../references/geogebra-syntax-manual.md](../references/geogebra-syntax-manual.md) 和 `scripts/ggb/documented_commands.json` 里查。引号里的文字不算。

## B. 视图(`viewport_contract`)

- [ ] **[阻断]** 有 `SetCoordSystem(x_min, x_max, y_min, y_max)`,**数值与分镜的 `coordinate_bounds` 一致**。
- [ ] **[阻断]** 重要的对象、标签、文字**严格落在窗口内并留有余量**,不靠用户缩放或平移。恰好压在边界上算越界。(无限的 `Line` / `Ray` 可能被判成越界,见 05g;分镜允许它有端点时,可以试试写成 `Segment`。)
- [ ] **[阻断]** 构造没有小得缩在一角,也没有挤在一个过宽的窗口里。主体占宽度约 45% 到 80%、高度约 35% 到 75%。
- [ ] **[质量]** 窗口宽高比和画布(960×540,约 1.78)差得不远;差得远时圆可能显得像椭圆,可以试试放宽 x 的跨度,或告诉用户。窗口本身以分镜 `coordinate_bounds` 为准。
- [ ] **[质量]** 重要几何大致在 x∈[-6.5, 6.5]、y∈[-3.5, 3.5] 内(默认窗口下)。
- [ ] **[推荐] `geogebra_3d_viewport`**:分镜要求 3D 视图或用了 3D 对象时,设置了合适的 3D 视图和相机朝向。

## C. 命令与语法(`geogebra_syntax`)

- [ ] **[阻断]** 命令名和语法形式都在手册里;没有发明的别名、工具名、猜出来的重载、简写赋值。
- [ ] **[阻断]** 没有手册禁止的形式:`Triangle(...)`、`Rectangle(...)`、`RegularPolygon(...)`、`v = (1, 2)`、`A = (1, 2)`、`SetColor(f, 255, 0, 0)`、`Rotate(A, 45deg, B)`、`SetFontSize(...)`、`BackgroundBox(...)`、`PointOn(...)`。
- [ ] **[质量]** 坐标点用 `Point({x, y})`,多边形用 `Polygon(...)`;用 `pi` 不用 π;弧度不用度数符号。
- [ ] **[质量]** 颜色是**十六进制字符串**:`SetColor(对象, "#1D4ED8")`。没有命名颜色。
- [ ] **[质量]** 样式和脚本命令在被引用的对象**创建之后**。
- [ ] **[质量]** 不确定的写法,换成了更常见、稳定的命令。

## D. 与分镜的一致性(`storyboard_contract_compliance`,强制)

- [ ] **[阻断]** 保住了分镜的硬约束(`constraints`、`notes_for_codegen`、场景顺序、连续性)。
- [ ] **[阻断]** **没有创造分镜里没声明的、学习者看得见的对象**:标签、说明文字、公式、标记、辅助叠加、辅助几何。一个都不能有。
  - 判断:列出脚本里所有可见对象,逐个对到分镜里的某个 id。
  - 后台辅助对象允许,但**必须不可见**。
- [ ] 每个 `notes_for_codegen` 条目都落实了:具体的范围、端点、可见性、生命周期、样式、布局指令,**精确体现**。
- [ ] **[推荐] `visibility_progression`**:场景间的可见性和高亮推进连贯,保住了分镜里对象状态的推进。

## E. 几何(`geometry_consistency`,强制)

- [ ] **[阻断]** 有 `intersection_of`、`reflection_across`、`midpoint_of`、`projection_onto`、`connects_points`、`line_through_points`、`ray_from_to`、`angle_between`、`right_angle_at`、`arc_sweep` 的对象:**自己从约束的 refs 算一遍预期几何**,或确认用了原生命令。数值坐标只在源几何固定、且与推导关系一致时才可接受。
  - 以下判失败:与推导不一致;源对象会动而它是过期的;抄了场景 `placement` 而丢了依赖语义;无视 `notes_for_codegen` 里明确的范围、端点或可见性。
- [ ] **[阻断]** `moves_on_object` / `lies_on`:对象用有文档的、保持依赖的写法(`Point(path)`、`PointIn(region)`),**不是自由坐标**。
- [ ] **[阻断]** `on_side_of` / `same_side_of` / `opposite_side_of`:初始就在声明的侧;没有"在线上"约束时不在边界上。
- [ ] **[阻断] `angle_and_attachment`**:角、直角、弧标记用真正声明的顶点或锚点、有序的边界;扇形正确;角没有扫过错误的扇形。
  - 若分镜写"P 点处 AP 与 l 的夹角",AP 和 l **都经过 P**。
- [ ] **[质量]** 没有为迎合某个 `Angle` 写法而造辅助点、重复线(`minimize_helpers`)。

## F. 交互性(`geogebra_interactivity`,强制)

**GeoGebra 是交互介质,丢失交互性是阻断问题。**

- [ ] **[阻断]** 分镜里有 `moves_on_object`、`moves_along_range`、`slider_driven`、`follows_path`,或明说可拖动/可移动的对象,脚本里**保住了直接交互**。
- [ ] **[阻断]** 直接可拖的受约束点用 `Point(path)` 或 `PointIn(region)`。
- [ ] **[阻断]** **没有**把可拖动的点写成 `Point(path, 数值常量)`、`Point({x, y})` 加固定、`Intersect(...)`、`Reflect(...)`、`Midpoint(...)` 等静态/依赖构造。
- [ ] **[阻断]** 没有对分镜说应该可动的对象 `SetFixed(对象, true)`。
- [ ] `Point(path, 滑块)` 只在分镜明确要滑块控制、且滑块可见可用时才出现。
- [ ] 有范围限制的可拖动点:先建有边界的路径(`Segment`、`Ray`、受限路径、滑块定义域),再 `Point(path)`。
- [ ] 分镜里**固定**的点,没有依赖时,是独立锚点并 `SetFixed(点, true)`。
- [ ] **验证后核对**:`mv_ggb_render.py` 报告的 `draggable` 里,有所有分镜要求可拖的点。(提示:`Point({x, y})` 拖不动;`Point(path)` 和 `PointIn(region)` 能拖;裸坐标 `A = (x, y)` 能拖但手册禁止。分镜要自由拖动的点又按手册写不出时,可以先问用户。)

## G. 对象身份与连续性(`object_identity`,强制)

- [ ] **[阻断]** 对象 id/名字稳定;辅助对象没有被当成分镜对象;同样的端点上没有冗余的重复对象。
- [ ] **[阻断]** 已创建的对象**沿用**,没有用同一个 id 另建一个。
- [ ] **[阻断]** **没有名字冲突**(自动命名的对象可能被覆盖):用了 `Polygon` 之后,你自己的对象没有覆盖它自动建的边 `a`、`b`、`c`(以及 `a_1`、`b_1`、`d`、`e`……)。
  - 判断:每个 `Polygon(...)` 之后,检查后面有没有同名的赋值。
- [ ] 点的名字大写开头,向量小写开头;没有保留名(`x`、`y`、`e`、`i`、`pi`、`sin` ……)。
- [ ] 下标用 `_`,撇号用 `'`;ASCII 拼写的 id 翻译成原生名(`Bprime` → `B'`、`Pstar` → `P_{*}`、`P1` → `P_{1}`)。
- [ ] 名字简洁:`l` 而不是 `lineL`。

## H. 标签与文字

- [ ] **[质量]** 几何用**原生标签**,没有 `A` 加 `aLabel` 这样的伴随文字对象。冗余的几何加标签配对,保留几何、丢多余标签。
- [ ] **[质量]** 需要换标签文字用 `SetCaption`,显示/隐藏用 `ShowLabel`。
- [ ] **[质量]** 独立的 `Text` 只用于覆盖说明、公式、计数器、标题、与原生标签含义不同的文字。
- [ ] **可见的中文保持中文**(`title`、`goal`、`narration`、对象 `content`),命令名是英文,后台标识符是 ASCII。
- [ ] 文字的锚点位置够靠内:一个汉字约 0.3 到 0.4 个坐标单位宽,别把长文字放在靠右。
- [ ] 公式用 `FormulaText`。

## I. 样式与颜色

- [ ] 样式只在分镜明确写了的地方应用;没有凭一般视觉原则自己加透明度、线宽、强调。
- [ ] 对比度:非文字前景与白色 `#FFFFFF` ≥ 3.0;文字与自己的背景 ≥ 4.5(没有背景按 `#FFFFFF`)。
- [ ] 颜色按概念分配,整个脚本里含义一致。
- [ ] 样式键的映射正确:`stroke_color` → `SetColor`;`fill_opacity` → `SetFilling`;`stroke_width` → `SetLineThickness`;`line_style` → `SetLineStyle`;`point_size` → `SetPointSize`;`point_style` → `SetPointStyle`;`decoration` → `SetDecoration`;`label_visible` → `ShowLabel`;`z_index` → `SetLayer`;`stroke_opacity` → `SetLineOpacity`。

## J. 场景指令

- [ ] 有 `# AUTOGEN_SCENE_BUTTONS_BEGIN` / `END` 块,每个场景一行 `# @scene {...}`。
- [ ] **JSON 只有 `id`、`title`、`show`、`hide` 四个字段**。没有 `setValue`、`commands`、`actions`、`state`、`sceneState`。
- [ ] `show` / `hide` 里的名字都是**最终存在**的对象名(改名后同步更新了)。
- [ ] 场景指令的顺序与分镜场景顺序一致。
- [ ] 场景间的推进靠可见性和已有对象的变化,而不是不断新增对象。

## K. 质量

- [ ] **[推荐] `layout_and_readability`**:坐标、标签、样式、对比度、初始视图可读、连贯。
- [ ] **[推荐] `supported_equivalence`**:用白名单里的替代实现是可以的,只要保住教学意图;只有替代让构造不连贯、有误导或不受支持时才算失败。
- [ ] **[推荐] `minimize_helpers`**:没有只为迎合某个语法形式而造的辅助点、重复线或代理脚手架。
- [ ] **[阻断] `teaching_evidence`**:结果文字或标签有对应构造出的几何支撑;没有语义错误的替换(比如分镜要整张网格却只画了一个边框)。
- [ ] 一个不被支持的命令提供的视觉效果(字号、背景框、卡片),用已有命令的组合**重新表达**了,而不是直接去掉。

## 评审的输出格式

要像平台那样记录评审结果,每条规则这样记:

```json
{
  "rule_id": "geogebra_interactivity",
  "requirement": "分镜要求可拖动的点保持直接交互",
  "status": "pass",
  "severity": "mandatory",
  "evidence": "具体的代码证据和分镜对应处;not_applicable 时说明为什么不适用"
}
```

- `status`:`pass`、`warn`、`fail`、`not_applicable`;`severity`:`mandatory`、`recommended`、`advisory`。
- `approved_for_render`:**只有所有强制项都是 `pass` 或 `not_applicable`,且没有阻断问题时才是 `true`**。
- 每个强制项的 `fail` 必须有对应的阻断问题和修订指示。
- 白名单类的发现(`api_whitelist_warning`)是**警告**:记 `warn`,不能仅因它们把 `approved_for_render` 设为 `false`。
- 平台的评审**不重复**后面的几何评估:越界、重叠由阶段 5 检查。
- 这个格式不是强制的。要写出结果文件时字段名用 snake_case。

## 检查之后

- 发现问题就**直接改**,改完再核对。
- 平台默认评估最多 4 次、修复最多 3 次。仍有强制项失败时,**如实告诉用户**。
- 修复完要自己核对"平台会拒绝"的几条(见 04g):没有渲染阻断项;场景指令没被删、顺序没变;没有大幅缩水。
