# 分镜检查清单

> **目标是 GeoGebra 时**:这份里写着 "Manim" 的条目不适用,另见 [../playbooks/03g-geogebra-storyboard.md](../playbooks/03g-geogebra-storyboard.md) 末尾的"GeoGebra 补充检查"。

自检用。平台里这些由校验器自动检查;你没有脚本,所以**逐项对照**。发现问题就改,改完再核对一遍。

每项标了"怎么判断"。带 **[阻断]** 的会让后续阶段出错(代码阶段读不到、几何画错、渲染失败),带 **[质量]** 的影响观感,不阻断流程。

## A. 结构完整性

- [ ] **[阻断] 场景数 = 推理图节点数**,顺序与 `teaching_order` 一致。
  - 判断:数 `scenes` 的长度,对照图的节点数。
- [ ] **[阻断] 每个场景都有 `title`、`goal`**。
- [ ] **[阻断] `object_registry` 里每个对象都有 `id` 和 `kind`**,且 **id 不重复**。
  - 判断:把所有 `id` 列出来,找重复。
- [ ] **[阻断] 场景补丁和动作目标里引用的每个 id 都在 `object_registry` 里。**
  - 判断:对 `entering_objects`、`persistent_objects`、`exiting_objects` 里的每个 `id`,以及每个 `actions[].targets` 的每一项,到注册表里查。
- [ ] **[阻断] 同一个场景的同一个补丁列表里,没有重复的 id。**
- [ ] **[阻断] 没有空 id、空目标。**
- [ ] **[阻断] 顶层有 `coordinate_bounds`,且 `x`、`y` 各有数值 `min` 和 `max`。**
- [ ] `placement.positioning` 只能是 `absolute` 或 `relative`(或不写)。

## B. 对象生命周期

- [ ] **[阻断] 补丁里没有 `kind`、`content`、`constraints`。**(平台落盘时会清掉,但你不应该依赖这一点。)
- [ ] **[阻断] 第一个场景的 `persistent_objects` 和 `exiting_objects` 为空。**
- [ ] **上一场景结束时仍可见的每个对象,在本场景里要么在 `persistent_objects`,要么在 `exiting_objects`。** 不要让对象悄悄消失。
  - 判断:维护"当前可见"集合。场景结束时:可见 = (上一场景的可见 − 退场) ∪ 进入 ∪ 持续。
- [ ] 重新进入的旧对象放进 `entering_objects`,**不在** `new_objects` 里重复定义。
- [ ] **[质量]** 临时的标注、对比辅助、高亮覆盖,说完要点后有退场或调暗的计划。
- [ ] **[质量]** 同一场景里同时可见的主要元素不超过大约 10 个(Manim 里前景最好 6 到 8 个);超过 12 个就必须调暗、分组或让已完成使命的退场。

## C. 标识符与文字

- [ ] **[阻断] 所有后端标识符是 ASCII**:`scene_id`、对象 `id`、约束 `id`、`actions[].targets`、约束 `refs` 的键和值。
  - 判断:扫一遍这些字段,找码位大于 0x7F 的字符(弯引号 `‘ ’ “ ”`、长破折号 `– —`、减号 `−`、乘号 `×`、箭头、撇号 `′`、对勾、全角空格、Unicode 运算符)。找到就改成 ASCII,并同步修正所有引用它的地方。
  - **只管标识符。** `title`、`goal`、`narration`、对象的 `content`、动作的 `description` 里的中文和 `′` 都要保留。
- [ ] 学习者可见的自然语言(`title`、`goal`、`narration`、`content`)是中文,没有被翻译成拼音或英文。
- [ ] **[质量]** `kind=text` 的几何标签 `content` 只写数学名称:`B′`、`l`、`AB`、`P_min`,不是 `反射点B′`、`直线l`、`线段AB`。
- [ ] **[质量]** 对象 id 简洁、不带类型:`AB`、`P`、`l`,不是 `segmentAB`、`PointP`。

## D. 约束(几何关系)

这一节错得最多,请逐条对。**对每个有约束的对象,把它的每条约束对照 [constraint-catalog.md](../references/constraint-catalog.md) 检查。**

- [ ] **[阻断] `domain` 是 11 个域之一**,`relation` 是目录里的关系名(不是自造的)。
- [ ] **[阻断] `strength` 是 `hard`、`repair_hard`、`soft` 之一。**
- [ ] **[阻断] refs 的角色名是目录里的规范名**,必填的都有。没有 `seg1`/`seg2`、`line1`/`line2`、`ray`/`support`、`markers`、`phase` 这类自造的名字。
- [ ] **[阻断] 必填参数都有**(比如 `rotate_about` 要有 `angle`,`on_side_of` 要有 `side`,`point_at` 要有 `coordinate`,`angle_between` 要有 `sector`)。
- [ ] **[阻断] 枚举参数的值在允许范围内**(比如 `sector` 只能是 `smaller`、`interior`、`exterior`、`reflex`、`directed`、`right`)。
- [ ] **[阻断] `parameters` 里没有对象 id。** 对象引用只能在 `refs` 里。
- [ ] **[阻断] 约束引用的每个对象 id 都存在。**
- [ ] **[阻断] 对象级约束写在拥有者对象上**,且 `refs` 里包含拥有者自己的 id。
  - 判断:看目录里这条关系的"拥有者角色",取 refs 里该角色的值,那个对象才是它该在的位置。`label_for` 的拥有者是 `label`,不是 `anchor`;`point_at` 的拥有者是 `point`,不是父线。
- [ ] `lies_on` 只用于点**恰好**在支撑对象上;"在上方/下方/左/右"用的是 `on_side_of`。
- [ ] 凡是有依赖的对象(中点、交点、对称点、垂足、标签跟随……)都有约束,不是只靠坐标暗示。
- [ ] 可移动但受限的对象,有写明路径和范围的运动约束。

## E. 位置与坐标

- [ ] **[阻断] 坐标衍生的对象没有 `placement`。**
  - 判断:对象有一条目录里标"坐标衍生:是"的约束,且它是拥有者,那它在所有场景补丁里都不能带 `placement`。典型:交点、中点、垂足、对称点、旋转像、`label_for` 附着的标签、角和弧标记。
- [ ] **[阻断] 解出的位置严格在 `coordinate_bounds` 内。** 等于边界也算越界。
  - 判断:对每个场景里每个可见对象,把它的位置解出来(相对放置要先从锚点解),检查 `min_x - padding ≥ bounds.x.min` 之类。贴边就算错。
- [ ] **[阻断] 2D 题:没有 `placement.z`,没有 `coordinate_bounds.z`,没有 `coordinate_bounds_update.z`。** 图层顺序用 `style.z_index`。
- [ ] 3D 题:`coordinate_bounds` 有 `z` 的 `min`/`max`,写了 `camera_plan`。
- [ ] 衍生对象跑出画面时,调的是**源对象**或整组,不是衍生对象本身的坐标。
- [ ] **[质量]** 多个对象在同一场景里的位置没有明显重叠(判断:同一个场景里相邻对象的包围范围是否交叠;相交是被允许的几何关系除外,比如点在线上)。
- [ ] **[质量]** 公式靠边放,不压在主图形上;留有空白。

## F. 角、弧、直角标记

对每个 `kind` 是 `angle_marker`、`arc`、`arc_marker`、`right_angle_marker` 的对象:

- [ ] **[阻断] 有对应的测量约束**:弧要 `arc_sweep`,直角要 `right_angle_at`,普通角要 `angle_between`。
- [ ] **[阻断] 约束的 refs 包含:标记自己、顶点(或圆心/锚点)、有序的起始边界、有序的终止边界。**
- [ ] **[阻断] 约束 refs 里引用的每个 id 都存在。**
- [ ] **[阻断] 每条边界线都过顶点。**
  - 判断:边界对象必须有一条结构化的连接约束(`connects_points`、`line_through_points`、`ray_from_to`),它的端点里包含顶点。垂线或法线必须作在顶点处。
- [ ] 参数写明了显示哪个扇形(小角/优角/有向)和方向。
- [ ] 显示等角时,两个标记对称地从源射线定义。

## G. 颜色与样式

- [ ] **[阻断] 所有颜色是 `#RRGGBB`**(6 位十六进制)。没有命名颜色、8 位十六进制、RGB 字符串、CSS 颜色、渐变、阴影、嵌入 alpha。
- [ ] **[质量] 对比度达标**(Manim 背景默认 `#000000`)。
  - 非文字的前景色与背景对比度 ≥ 3.0。
  - 文字、标题、公式、标签与它自己的背景对比度 ≥ 4.5;没有背景就和 `#000000` 比。
  - 对比度怎么算:相对亮度 L = 0.2126·R + 0.7152·G + 0.0722·B(R、G、B 先从 sRGB 转线性:c ≤ 0.03928 则 c/12.92,否则 ((c+0.055)/1.055)^2.4),对比度 = (亮的 L + 0.05) / (暗的 L + 0.05)。
  - 常见低对比:黄字配白底、白字配浅黄底、深蓝配黑。
  - **什么算"文字对象"**:`kind` 是 `text`、`equation` 之类的文字渲染类型,**或者样式里写了 `font_size` / `font_family`**。后者也按 4.5 的文字阈值算,所以给图形随手加 `font_size` 会让它被按文字检查。
  - 文字对象的"自己的背景"是显式写了 `fill_color` 且 `fill_opacity > 0` 的填充色;卡片类对象的 `fill_color`、`stroke_color` 也算背景。有显式背景的前景色不再和 `#000000` 比。
- [ ] 每个对象只有**一个**带类型的 `style` 对象,没有样式数组,没有自造键。
- [ ] 只含描边的几何用 `stroke_opacity`,不用 `opacity`。
- [ ] 没有在 Manim 里用 `label_visible`、`point_size`、`point_style`、`decoration`。
- [ ] `font_size` 不小于 18。
- [ ] **[质量]** 颜色按概念分配,在整个分镜里含义一致,并记录在 `global_visual_rules`。
- [ ] **[质量]** 各场景在主色、布局、入场方式、视觉密度上有变化,不是一个模子。

## H. Manim 标签

- [ ] **[质量]** 教学必需的命名点、线、交点,都有显式的伴随标签对象(`kind: text` 或 `equation`)。
- [ ] 每个伴随标签有一条 `attachment/label_for` 约束,refs 是 `{label, anchor}`,写在**标签对象**上。
- [ ] 伴随标签在场景补丁里**没有 `placement`**,只有 `style`。

## I. 动作与旁白

- [ ] **[阻断] 每个动作有 `order`、`type`、`description`。** `type` 是 `create`、`write`、`transform`、`highlight`、`move`、`fade_out`、`camera`、`restyle` 之一。
- [ ] 动作的 `description` 写清楚了可见的变化,不是"推进讲解"这类空话。
- [ ] 用户**没选旁白**:没有任何 `voiceover_text` 和 `expected_seconds`。
- [ ] 用户**选了旁白**:`voiceover_text` 是中文,只给关键动作写(一个场景大约 0 到 2 个)。
- [ ] **[质量]** 不到 10 秒的场景,叙述不超过大约 20 个词。

## J. 来源图形(有 `diagram.present = true` 时)

- [ ] **场景 1 先建立来源图形里观察到的初始图形**,然后才加解题构造。
- [ ] 来源描述里的点、线段、区域、标记的名字被保留(`A`、`B`、`P`、`arc_AB`……)。
- [ ] `coordinate_model` 的坐标、方程、范围、依赖公式,被转成了约束或 `notes_for_codegen`。
- [ ] `ambiguities` 里来源已确定的选择(哪一侧、顺逆时针、近远交点、劣优弧、内外),被转成了**硬约束**。
- [ ] `unknowns` 里的动点或从属量,在场景 1 或第一个相关场景里被展示出来,但没有提前解题。
- [ ] 场景 1 里没有解题用的辅助对象。

## K. 与推理图的一致性

- [ ] 每个场景讲的就是对应节点的 `step`,没有加入图里没有的解法分支。
- [ ] 与 ProblemBundle 冲突时,以 ProblemBundle 为准。
- [ ] 每个场景的 `step_refs` 是对应节点的 `step` 文本。

## 检查之后

- 发现问题,**直接改**,改完再核对一遍。
- 一般最多修 5 轮(平台的默认上限);超过了还有问题,**如实告诉用户剩余的问题**,让用户决定是继续还是带着警告进入代码阶段。不要假装通过。
- 修的时候**不要改变场景数**。平台里整理前后场景数不一致会被直接拒绝。
- 修复布局问题时优先:移动源对象或整组 → 缩放 → 再考虑改动单个对象。不要为了让某个检查通过,把衍生对象的位置写死。
