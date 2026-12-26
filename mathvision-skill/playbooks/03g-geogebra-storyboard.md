# 阶段 3(GeoGebra):分镜的差异

> 目标是 GeoGebra 时,**先读 [03-visual-storyboard.md](03-visual-storyboard.md)**(分镜的大部分规则两种目标通用),**再读这份**:它只讲不同的地方。
> 提炼自平台的 `VisualDesignPrompts.GEOGEBRA_SYSTEM`、`NarrativePrompts.GEOGEBRA_RULES`、`SystemPrompts` 里的 GeoGebra 规则(命名、颜色、视口、场景指令)、`StoryboardSchemaPrompts`(`actionSchema`、`STYLE_SCHEMA`)、`StoryboardJsonBuilder`(去掉旁白字段)、`VisualDesignNode.stripGeoGebraDefaultPlaceablePlacements`、`StoryboardConstraintCatalog`。
> 格式见 [../formats/narrative.md](../formats/narrative.md)。检查清单:[../checklists/storyboard.md](../checklists/storyboard.md) 加上这份末尾的"GeoGebra 补充检查"。

## 先想清楚:这个介质不一样

Manim 是**动画介质**:对象一个个出现、移动、消失,有时间轴和旁白。GeoGebra 是**交互构造介质**:所有对象存在于同一个构造里,**学习者自己拖动**去发现规律。

平台让视觉设计"为 GeoGebra 设计,把它当交互构造介质",而不是 Manim 的折中版本。所以设计的出发点变了:

- **优先用可拖动、受约束、可移动的构造元素做直接的视觉推理**,而不是大段文字解释。
- 让学习者**先通过一个可操作或受约束的构造看见**,再用辅助文字对比或解释。
- 尽量围绕**一个稳定的构造**展开,别每个场景换一张新图。
- 公式支撑视觉论证,不要取代它。
- 某个推理步骤本来不可见:设计一个**忠实的、基于构造的替代物**(proxy)。
- 描述动作时用**可读的构造布局和清晰的标签位置**,不用类似动画的编排语言。

## 和 Manim 分镜的差异

| | Manim | GeoGebra |
| --- | --- | --- |
| 旁白 | 有(`voiceover_text`、`expected_seconds`) | **没有**。动作里**不写** `voiceover_text` 和 `expected_seconds`(平台生成 GeoGebra 分镜时这两个字段根本不在 schema 里) |
| **阶段 3 开头问"要不要旁白"** | 要问 | **不要问**。GeoGebra 没有旁白 |
| 标签 | 要建显式的伴随文字对象(`label_for`) | **用原生标签**,**不要**为几何名字另建文字对象 |
| 时间 | `duration_seconds`、动作的节奏 | 没有时间轴。`duration_seconds` 可以保留作粗略的重要性提示,但不会被执行 |
| 场景 | 顺序播放 | 切换**可见性**(预览页里是一排场景按钮) |
| 背景 | 黑 `#000000` | **白 `#FFFFFF`** |
| `style` 里的 `point_size`、`point_style`、`decoration`、`label_visible` | **不要写** | **可以写**,分别对应 `SetPointSize`、`SetPointStyle`、`SetDecoration`、`ShowLabel` |
| 对象持久性 | 对象退场就从画面移除 | **对象全局持久**,"退场"只是隐藏。每个多余对象都是**永久的杂乱** |

## 标签:不要伴随文字对象

这是和 Manim 最容易搞反的一条。**03 里的"Manim 里的标签:必须是显式的伴随对象"那一节,GeoGebra 不适用。**

- 点、线、线段、射线、圆、多边形这些**有名字的几何对象**:名字**就是**它的原生标签。如果可见的文字只是对象自己的名字或符号,**不要另建分镜对象**。
- **不要**出现 `A` 加 `aLabel`、`lineL` 加 `labelL`、`circleO` 加 `labelO` 这样的冗余配对。
- 只有这些才建独立的 `text` 或 `equation` 对象:覆盖层说明、公式、计数器、标题、解释性标注,以及**语义上不同于对象原生标签**的文字。
- `attachment/fixed_overlay` 约束主要给**解释性文字、计数器、标题、公式**这类固定在视口里的覆盖层。对属于构造本身的几何点、线、圆、角标记、靶心式高亮,用 `construction` / `constraint` / `motion` / `marker` 类约束,**不要用覆盖层语义**。
- 想让某个对象的标签显示或隐藏,用 `style.label_visible`(它对应 GeoGebra 的 `ShowLabel`)。

## 对象要少:GeoGebra 里每个多余对象都是永久杂乱

- 用**样式变化**(颜色、线宽、虚线)去强调已有对象,**不要**在同样的端点上再建一个视觉重复的对象。
- 用已有对象的**重新着色、移动、重新命名**代替新建。
- 当一个衍生对象(角标记、中点、交点、对称点)能**直接引用现有对象**完全定义时,就直接引用,不要另造辅助点、辅助线。
- 角、直角、弧标记:在结构化的 `angle_between` / `right_angle_at` / `arc_sweep` 约束里写**完整的被度量几何**(标记/弧、顶点或圆心、有序的边界、扇形/方向),**不要**为某个 Angle 写法造辅助点。
- 偏好 `kind = text` 或 `equation`,**少用** `text_card`、`formula_card`。除非卡片本身就是教学必需的,否则直接显示文字,不要背景框。

## 交互意图要写进分镜(阻断项的源头)

GeoGebra 的"可拖动"是语义的一部分,必须在分镜里**说清楚**,代码阶段才能保住:

- 点是**可拖动**的:写 `motion/moves_on_object`(沿某个对象动)或 `motion/moves_along_range`(在范围内动)约束,带上 `range`。**不要只在 `description` 里写"拖动 P"**。
- 点是**滑块驱动**的:写 `motion/slider_driven`,并保证有可见的滑块对象。
- 点沿路径走:`motion/follows_path`。
- 点**固定**:没有运动约束就是固定的。如果它是独立锚点,不写运动约束。
- 受约束的点,**同时编码依赖和运动**:`lies_on` 加 `moves_on_object`。
- 有范围限制的运动,把范围写进 `range` 参数或 `notes_for_codegen`(具体的端点、可见性、生命周期)。
- 对要被拖动去"发现规律"的构造,先在一个场景里**摆好**(问题情境),再在下一个场景里**让学习者拖**(揭示目标量怎么变),这个分开仍然值得。

这些写法在 [../references/constraint-catalog.md](../references/constraint-catalog.md) 的 `motion` 域里查。

## 位置:这几类约束的对象不带场景 `placement`

03 里讲过"坐标衍生的对象不带 `placement`"。GeoGebra 在此之上**多一条**:

平台在设计每个场景后,对 GeoGebra 目标还会**额外清掉**这些关系的拥有者对象的场景 `placement`(`geoGebraDefaultPlaceable`):

- `constraint/lies_on`
- `motion/moves_on_object`
- `motion/moves_along_range`
- `motion/slider_driven`
- `motion/follows_path`

原因:这些对象的**初始位置由 GeoGebra 的构造命令决定**(`Point(path)` 把点放在路径上的某个默认位置),分镜里再写一个坐标,既多余又可能与约束冲突。所以:

- 一个受这些约束的点,**不要**写 `placement`;初始位置交给代码阶段用约束命令决定。
- 想要它初始在路径上的某个具体位置,把意图写进 `notes_for_codegen`(例如"P 初始靠近 A 端"),不要写坐标。
- 平台落盘时会替你清掉(你写了也会被去掉),但**不要依赖这一点**。

## 坐标范围与视图

- 分镜的 `coordinate_bounds` **就是 GeoGebra 的初始视图**:代码阶段会用它生成 `SetCoordSystem(x_min, x_max, y_min, y_max)`。
- 所有解出的位置**严格落在 `coordinate_bounds` 内**,等于边界也算越界(和 Manim 一样)。
- **不要用一个大得多的范围来塞下对象**:让主体占宽度约 45% 到 80%、高度约 35% 到 75%。对象太小、太挤时,**更新分镜范围、或缩放铺开构造**,别硬撑。
- 保留分镜里的大数值,通过坐标系显示,不要改写成屏幕位置。
- **提示:宽高比。**GeoGebra 的预览画布是 960×540(约 1.78),窗口会被拉伸到画布上;`coordinate_bounds` 的宽高比和它差得远时,x、y 缩放不一致,圆可能显得像椭圆、等长看起来不等长。几何题里这很显眼。设计坐标范围时可以**试试**让 x 的跨度约为 y 的跨度的 1.78 倍(例如 x∈[-7.1, 7.1]、y∈[-4, 4]);范围以数学需要为准,不为此牺牲正确性。
- 2D 题不写 `z`(和 Manim 一样)。3D 题见 04g 的"3D"一节(第一版 3D 没验证过)。

## 命名:GeoGebra 的原生数学风格

平台对分镜 id 的要求,GeoGebra 下**更具体**,因为 id 会直接变成命令里的对象名:

- **点以大写字母开头**:`A`、`P_1`。**向量以小写字母开头**:`v`、`u`。线、圆等其他对象可以小写开头:`l`、`c`、`tri`。
- 下标用 `_`,撇号用 `'`。
- 简洁不冗余:`l` 而不是 `lineL`,`c` 而不是 `circleC`。
- **ASCII 拼写的 id 翻译成原生名**:
  - 末尾 `prime` → 撇号:`Bprime` → `B'`
  - 末尾 `star` → `P_{*}`:`Pstar` → `P_{*}`
  - 末尾数字 → 下标:`P1` → `P_{1}`
  - 末尾像 `opt`、`max`、`min`、`avg` 的数学修饰词 → 下标:`Popt` → `P_{opt}`
  - 分镜里已经用了 `B'`、`P_{opt}` 这样的原生名就**原样保留**。
- **不要用保留名**:`x`、`y`、`z`、`xAxis`、`yAxis`、`zAxis`、`e`、`i`、`pi`、`sin`、`cos`、`tan`、`exp`、`log`、`ln`、`abs`、`sqrt`、`floor`、`ceil`、`round`、`random`、`arg`、`gamma`、`beta`、`sec`、`csc`、`cot`。
- **提示:`Polygon` 自动建的边。**`Polygon(A, B, C)` 会自动建名为 `a`、`b`、`c` 的三条边。分镜里若再有一个对象 id 是 `a`、`b`、`c`(或 `a_1`、`d`、`e` 等),写成代码时可能把多边形覆盖掉(见 04g 的"自动命名的对象可能被你的名字覆盖")。可以**尽量让分镜的对象 id 避开单字母小写名**,尤其是同时有多边形的时候。
- 所有后端标识符(场景 id、对象 id、约束 id、动作目标 id、GeoGebra 对象名)仍是 ASCII;学习者看到的文字仍是中文。

## 颜色与样式

- 背景默认白色 `#FFFFFF`:
  - 非文字的前景色与白色的对比度 ≥ 3.0;
  - 文字、标题、公式、标签、标注与它自己的背景对比度 ≥ 4.5,没有背景按 `#FFFFFF` 算。
- 颜色格式同 Manim:只用 6 位十六进制 `#RRGGBB`,不用命名颜色、8 位十六进制、RGB 字符串、CSS 颜色、渐变、阴影、模糊、发光;透明度单独写。
- **允许的样式键**:`color`、`fill_color`、`stroke_color`、`highlight_color`、`stroke_width`、`line_style`(`solid` / `dashed` / `dotted` / `dash_dot`)、`opacity`、`fill_opacity`、`stroke_opacity`、`font_size`、`point_size`、`point_style`、`decoration`、`label_visible`、`z_index`、`radius`、`marker_size`、`padding`、`corner_radius`。参考 [../references/geogebra-style-reference.md](../references/geogebra-style-reference.md)。
- 颜色按**概念**分配,不按对象随意分配。同一概念整个分镜里同一种颜色。
- `style` 必须是**单个带类型的对象**,不是数组。要建独立对象去表达标签、徽章、辅助轮廓、卡片、标注,不要把"附属层"编码进别的对象的 `style`。
- `notes_for_codegen` 是硬约束:只用于辅助对象的可见性、网格/坐标轴策略、标签策略、调色板一致性、强调层次这类**下游必须保住**的指令。

## 场景:可见性的切换

GeoGebra 没有时间轴,分镜的"场景"在最终产物里是**可见性的切换**。设计时要有这个意识:

- 每个场景对应一个按钮;点按钮 = 把这个场景的 `show` 对象显示、`hide` 对象隐藏。
- 一个场景的可见集合 = (持续对象 ∪ 进入对象) − 退场对象。**退场对象只是被隐藏**。
- 场景没有可见对象,就不会有按钮。
- 初始画面是**第一个场景**的状态。所以场景 1 就要把初始构造摆好。
- 场景之间的推进,靠**可见性和已有对象的变化**表达,不是不断新增对象。这和 Manim"优先变换已有对象"是同一个原则。
- `actions` 在 GeoGebra 里**不会被"播放"**。它们被翻译成**构造顺序、可见性、高亮状态或辅助开关**。所以动作的 `description` 要写清楚**最终的可见状态**,不要写成一段动画编排。

## 3D

第一版的验证工具只覆盖 2D 图形视图。3D 题的分镜,要写明 `camera_plan` 和 3D 视图的意图,并**如实告诉用户 3D 的 GeoGebra 输出没有经过验证**。

## GeoGebra 补充检查

在 [../checklists/storyboard.md](../checklists/storyboard.md) 的基础上,再对照这几条(那份清单里写着"Manim"的条目对 GeoGebra 不适用,见下):

- [ ] 动作里**没有** `voiceover_text`、`expected_seconds`。
- [ ] 没有为几何名字另建伴随文字对象;没有 `A` 加 `aLabel` 这样的冗余配对。
- [ ] 要拖动的点,写了 `moves_on_object` / `moves_along_range` / `slider_driven` / `follows_path`,带了 `range`;**不是**只在 `description` 里说。
- [ ] 受 `lies_on` / `moves_on_object` / `moves_along_range` / `slider_driven` / `follows_path` 约束的对象,**没有场景 `placement`**。
- [ ] `coordinate_bounds` 的宽高比接近 1.78;主体占宽度 45% 到 80%、高度 35% 到 75%。
- [ ] 点名大写开头、向量名小写开头;没有保留名;没有与 `Polygon` 自动边 `a` / `b` / `c` 冲突的单字母小写 id。
- [ ] 对比度按**白色背景**算(不是黑色)。
- [ ] 没有多余的、只为迎合某个语法形式而造的辅助对象。
- [ ] 第一个场景把初始构造摆好了。
- 那份清单里**不适用于 GeoGebra** 的条目:`H. Manim 标签`整节、`I. 动作与旁白`里关于 `voiceover_text` 的两条、"对比度达标(Manim 背景默认 `#000000`)"(改按白色)、"没有在 Manim 里用 `label_visible`、`point_size` ……"(GeoGebra 里**可以**用)。
