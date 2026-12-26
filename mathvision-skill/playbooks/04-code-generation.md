# 阶段 4:代码生成(code_generation)

> 提炼自平台的 `CodeGenerationPrompts`(Manim 部分)、`CodeEvaluationPrompts`(代码评审规则)、`CodeFixPrompts`、`SystemPrompts` 中的 Manim 公共规则,以及 `CodeGenerationNode`(静态骨架、逐场景拼装、运行时对象状态、约束摘要)和 `ManimCodeUtils`(静态规则)。
> 产物格式见 [../formats/code-result.md](../formats/code-result.md);检查清单见 [../checklists/code.md](../checklists/code.md);Manim 语法白名单见 [../references/manim-syntax-manual.md](../references/manim-syntax-manual.md)。
> **这份只讲 Manim。**目标是 GeoGebra 时读 [04g-geogebra-code-generation.md](04g-geogebra-code-generation.md)。

## 这个阶段要解决什么

把分镜变成一份**能被 Manim 渲染出来的 Python 程序**。分镜说"场景 2 里点 P 从 A 滑到 B,标签跟着走",这一步要把它写成真正会运行、几何正确、画面可读的代码。

分镜是**执行规格**,不是建议。分镜里的结构化约束和 `notes_for_codegen` 是硬性要求。这一步的主要风险有三个:

1. **几何写死**:把本该由约束推导出来的位置写成固定坐标,动点一动就错。
2. **坐标没走坐标系**:直接把世界坐标当成 Manim 屏幕坐标,画面比例失真或画出屏幕外。
3. **对象身份丢失**:跨场景重复创建同一个对象,或者靠列表下标取对象。

## 输入

- 阶段 3 的 Narrative(执行规格)。
- 阶段 1 的 ProblemBundle(权威:数学含义以它为准)。
- `scene_mode`(2d 或 3d)。
- 用户是否选了旁白(其实不用再问:分镜里有没有 `voiceover_text` 就已经决定了)。

## 推荐做法:静态骨架加逐场景方法

平台把程序拆成两部分,这是整个阶段最重要的设计,建议照做:

**1. 静态骨架(由你拼装,不用模型发挥)**:包含导入、`MainScene` 类、`construct()`、统一的坐标系和一组辅助方法。这部分是**固定模板**,见 [../references/manim-skeleton.md](../references/manim-skeleton.md)。直接用,不要改。

**2. 每个场景一个方法**:`scene_1`、`scene_2`……,每个方法体由你按分镜里对应场景写。骨架里的 `construct()` 按顺序调用它们。

这样做的好处:

- 坐标系、比例尺、对象注册表这些容易写错的基础设施,是固定的、已经被验证过的。
- 每个场景只需要关注自己的内容,上下文小,出错也容易定位。
- 渲染出错时,能定位到具体是哪个场景方法。

你可以改变这个做法(比如整体一次写完),但那样要自己保证坐标映射和对象注册表正确,出错的概率更高。

### 逐场景生成时,每个场景需要的上下文

逐场景写代码时,每个场景要看到四样东西。平台是自动拼出来的,你要自己整理:

| 上下文 | 内容 |
| --- | --- |
| **场景规格** | 这个场景的分镜(场景字段加补丁,**合并后的完整对象状态**,见下) |
| **运行时对象状态** | 前面场景已经创建了哪些对象;哪些现在可见,哪些已创建但当前不可见 |
| **约束摘要** | 本场景涉及的对象的结构化约束(含它们依赖的对象的约束) |
| **坐标范围说明** | 骨架已经提供了哪些辅助方法,不要重写 |

#### 场景规格:合并补丁

分镜里的场景只有补丁(`id` 加可选 `placement`/`style`)。写代码时你需要的是**每个对象在这个场景里的完整状态**:把注册表里的 `kind`、`content`、`constraints`,与场景补丁里的 `placement`、`style` 合并。按场景顺序,逐场景累积:

- 可见状态 = 上一场景的可见对象,再应用本场景的 `persistent_objects` 和 `entering_objects`,再去掉 `exiting_objects`。
- 补丁里的 `placement`、`style` 覆盖该对象之前的值。

#### 运行时对象状态

每个场景开始前,整理出两个列表:

- **currently_visible**:上一场景结束时仍然在屏幕上的对象 id。
- **already_created_but_currently_invisible**:已经创建过、但现在不可见的对象 id(比如退场了的)。

规则:这两个列表里的 id **已经创建过了**。本场景要用它们,就取 `self.objects["id"]`,**不要重新构造一个同 id 的新对象**。对象退场时,从画面里移除,但**保留** `self.objects["id"]` 这条记录,以便之后某个场景让它重新进场或变换。

对每个场景,还要说明每个补丁对象的状态:

| 状态 | 含义 | 该怎么写 |
| --- | --- | --- |
| reuse visible object | 已创建且当前可见 | 取 `self.objects[id]`,按补丁更新位置或样式 |
| re-add existing invisible object | 已创建但当前不可见 | 取 `self.objects[id]`,更新、加回场景、做入场动画。**不要重建** |
| first-time creation from storyboard id | 第一次出现 | 创建它,并 `register_object(id, mobject)` |

#### 约束摘要

对本场景里每个对象(进入、持续、退场,以及动作的目标),列出它在注册表里的约束,并**递归地包含它依赖的对象的约束**。每条约束写清楚:

- 对象 id 和类型。
- 约束的 domain/relation。
- 是不是**坐标衍生**,是不是**运动敏感**(查约束目录)。
- 拥有者对象和依赖对象。
- `strength`、refs、parameters、reason。

这份摘要的意义是:让你写代码时一眼看到"哪些对象的位置必须从别的对象算出来,不能写死"。

## 核心规则

### 1. 坐标必须走坐标系

分镜的 `placement` 是**世界坐标**,不是 Manim 的屏幕坐标。骨架已经提供了统一比例尺的坐标系,写代码时:

- 世界坐标点:`self.world_point(x, y)` 或 `self.c2p(x, y)`。
- 世界半径或度量长度:`self.world_radius(r)`。
- 世界坐标的圆:`self.world_circle(x, y, r, **kwargs)`。
- 世界坐标的弧:`self.world_arc(x, y, r, start_angle=..., angle=..., **kwargs)`。
- 世界坐标的向量:`self.world_vector(dx, dy)`。

**不要**:

- 用 `Dot([x, y, 0])`、`Line([x1, y1, 0], [x2, y2, 0])`、`.move_to([x, y, 0])` 这种把世界坐标当屏幕坐标的写法。
- 直接把分镜里的半径传给 `Circle(radius=...)` 或 `Arc(radius=...)`。
- 覆盖 `x_length`、`y_length`、`_mv_unit_scale` 或坐标辅助方法。
- 在场景方法里重新定义坐标轴、导入、`MainScene`、`construct()`。

屏幕固定的元素(标题、固定叠加、相机/界面位置)可以用屏幕坐标。

骨架让 x 和 y 共用**同一个均匀比例尺**,所以相等的世界长度画出来也相等,圆画出来是圆。

### 2. 衍生几何必须从源对象算出来

约束摘要里标了"坐标衍生"的对象,**不要写死坐标**,要从源对象计算,或者用 Manim 的原生构造:

- `reflection_across`、`midpoint_of`、`intersection_of`、`projection_onto`、`connects_points`、`line_through_points`、`ray_from_to`、`angle_between`、`right_angle_at`、`arc_sweep` 等:从约束的 refs 里取源对象,计算出结果。
- 如果源对象会动,衍生对象必须**持续跟随**:用 `always_redraw(...)` 或 updater,而不是只在开始时算一次。
- 数值坐标只有在源几何固定、且与推导关系一致时才可以接受。

对于非衍生但受约束的对象,场景里的 `placement` 是**优先的初始视觉状态**,可以微调以保证布局安全、可读或一致,但不要破坏约束。

### 3. 运动约束

- **`lies_on` / `moves_on_object`**:点必须**始终**留在支撑对象上,且不能超出指定 `range`。不要用 `.shift()`、`.move_to()` 或自由坐标让它可能离开支撑对象。用参数化运动(`ValueTracker`)加 `always_redraw` 或 updater,并对参数做夹紧。
- **`on_side_of` / `same_side_of` / `opposite_side_of`**:对象必须待在声明的一侧;没有别的约束说它在线上时,不要把它放到边界上。
- **附着约束**(`label_for`、`anchored_to`、`fixed_offset_from`):如果对象跟随一个会动的锚点,用 `always_redraw(...)` 或 updater 字面实现。给跟随移动对象的标签,优先 `add_updater` 重新定位已有标签(便宜),只有标签的**内容**随时间变化(比如实时坐标)才用 `always_redraw`。

### 4. 角、弧、直角标记

- 把分镜的 `angle_between`、`right_angle_at`、`arc_sweep` 约束当作**语义来源**:保持它声明的标记、顶点或圆心/锚点、有序边界、扇形、方向、侧。
- 选一个文档里有的 Manim API 形式,它要能保住这些 refs。**不要**为了方便,选一个会丢掉顶点或扇形语义的两线、三点或手画弧的写法。
- 当角是相对法线、辅助线或移动线段量的,在 `always_redraw(...)` 里从共同的顶点构造相关边界。
- 如果角的扇形可能有歧义,显式写 `quadrant=...`;分镜意图是内角或小角时,显式保持 `other_angle=False`。
- **不要**通过平移或旋转一个自由的标记去靠近顶点来放置它;也不要在场景要的是两个小等角时,误标成一个大的外角。
- 能引用分镜里已声明的边界对象就引用;只有 API 需要时才引入后端辅助射线、点或弧,而且要从声明的 refs 派生出来。

### 5. 只画分镜声明过的东西

- **不要创造分镜里没声明的、学习者看得见的对象。** 包括点标签、线标签、说明文字、公式徽章、辅助叠加、角标签。
- 觉得需要一个没声明的标签,**宁可不加**,也不要自己造。
- **不要**把 `style.label_visible` 当作创建标签的许可。只有分镜声明了显式的 `text` / `equation` 标签对象,才画标签。
- 分镜里的对象是**候选元素**,不是必须逐个渲染的清单。可以省略、合并、调暗、替换那些装饰性的、冗余的、造成拥挤的、已经被现有对象自然表达的元素。但省略一个对象**不能破坏**结构化约束、`notes_for_codegen` 或动作目标的语义;被省略的对象如果是动作目标,要用等价的已有对象、样式变化、标签或依赖安全的构造保住该动作的教学意图。
- **后端辅助变量**(用于坐标映射、计算、分组)允许存在,但**不能被显示、标注、动画、高亮**,也不能当作教学元素。它们不能带面向学习者的样式,除非分镜明确声明。

### 6. 样式:只做分镜明确写了的

- **不要**凭一般的视觉原则推断不透明度、颜色、线宽、可见性、强调或视觉层级。
- 样式只在以下地方出现时才应用:对象的 `style`、场景补丁的 `style`、具体的动作意图、具体的 `notes_for_codegen` 措辞。
- 把样式写进**文档里有的后端 API 位置**。不要把通用的分镜样式键复制进构造函数的配置字典,除非手册说那里有这些键。
- **透明度的 API 规则**(很容易写错,运行时才崩):
  - **不要**给 Manim 的对象或动画构造器传 `opacity=`(`Line`、`Arc`、`Dot`、`Circle`、`DashedLine`、`Arrow`、`Text`、`MathTex`、`VGroup`、`Circumscribe`、`Indicate` 等)。CE 的很多构造器会把未知关键字转给 `Mobject.__init__` 或 `Animation.__init__`,渲染时崩溃。
  - 先构造对象,再用有文档的方法设置透明度:整体用 `mob.set_opacity(...)`,描边用 `mob.set_stroke(..., opacity=...)` 或 `mob.set_stroke_opacity(...)`,填充用 `mob.set_fill(..., opacity=...)`,只有填充类图形才用文档里的 `fill_opacity=`。
  - 分镜的 `style.opacity` 的语义要翻译成上面这些 setter 调用,而不是把 `opacity` 原样复制进构造函数。
- **颜色**:用 6 位十六进制,如 `ManimColor("#3498DB")` 或 `"#3498DB"`。不要用 Manim 的命名颜色常量(`BLUE`、`RED`……)。在文件顶部定义共享的颜色常量(比如 `BG`、`PRIMARY`、`SECONDARY`、`ACCENT`)。**背景色:骨架没有设置背景色**(Manim 默认背景就是黑色 `#000000`,与分镜的默认背景一致)。所以只有当分镜明确用了别的背景时才需要设 `self.camera.background_color`;平台的提示词要求"每个场景设 `BG`",但骨架本身并不做这件事,是留给场景代码的。需要设置时,在 `scene_1` 里设一次即可。

### 7. 文字构造器

分镜的 `kind` 决定怎么渲染文字,**这是强制的**:

| 分镜 `kind` | Manim 构造器 |
| --- | --- |
| `equation` | `MathTex(...)` |
| `text` | `Text(...)` |
| `text_card` / `formula_card` | 应该避免;如果出现,渲染成不带背景框的普通 `Text(...)`,除非卡片本身是教学内容 |

- 避免 `Tex(...)`,除非分镜明确要非数学的 LaTeX 文字。
- `kind` 与 `content` 不一致时按内容判断:独立的公式、希腊字母当公式用、角记号、上下标、LaTeX 控制序列算数学文字;普通标签和文字片段算纯文字。**中文或自然语言里只夹着一个短符号标签(如 `P₀`、`B′`、`A_1`)的仍然是纯 `Text(...)`。**
- **中文**:用 `Text(..., font="Microsoft YaHei")` 渲染;公式保持 `MathTex(...)`。保持中文原样,不要翻译成拼音或英文。
- 简洁的数学标签**逐字渲染**:`kind=text` 的内容是 `B′`、`l`、`AB`,就渲染成 `B′`、`l`、`AB`,**不要**扩写成 `反射点B′` 这样的说明文字。
- 内容或约束里提到另一个对象时,那只是对象 id,不是重复声明类型。
- 不要硬编码数值化的 MathTex 子对象下标,比如 `formula[0][3:5]`。需要匹配变换时用 `{{...}}` 或 `substrings_to_isolate`。

### 8. 对象身份与连续性

- **用 `self.objects` 字典存对象,以分镜 id 为键。** 第一次创建一个对象时 `self.register_object("id", mobject)`(或 `self.objects["id"] = mobject`)。之后取用 `self.get_object("id")` 或 `self.objects["id"]`。这是**必须的**跨场景身份存储,不是可选的便利。
- **绝不**靠 `self.mobjects[index]`、`self.mobjects[-1]`、创建顺序或列表位置来取语义对象。`self.mobjects` 只能用于不带语义的整场景操作,比如完全清场时的 `Group(*self.mobjects)`。
- 动作的目标是已有的 id 时,动画化 `self.objects` 里的那个已有对象,不要悄悄创建副本。
- 优先**变换已有对象**,而不是淡出再重画同一个概念。
- 分镜保持一个基础图形持续时,保持它的身份稳定,只对必要的那一层做添加、高亮、调暗或更新。
- 遵循分镜的生命周期决定:持续的对象可以保持可见、调暗、变换或重新定位;退场对象应干净地离开,除非那会破坏连续性或硬约束。**不要为了降低密度而擅自增加退场。**

### 9. 动画与节奏

- **一个节拍 = 一个小的 `self.play(...)` 组,或一次稳定的视觉停留。**
- 每次重要揭示之后留出呼吸时间:`self.wait(...)`。重要公式出现之后,**至少 `self.wait(2.0)`** 再做下一个动画。
- 变化节奏:核心揭示放慢,辅助细节加快,关键洞察前后停顿更久。
- 优先"先看后听"的时间模式。
- 动画选择:
  - 首次出现:`Create`、`Write`、`FadeIn`、`GrowFromCenter`。
  - 学习者需要看到状态之间的连续性:`Transform`、`ReplacementTransform`、`FadeTransform`。
  - 引导注意力、不改变对象本身:`Indicate`、`Circumscribe`、`Flash`、`ShowPassingFlash`。
  - 持续的依赖:`always_redraw(...)`、`add_updater(...)`、`ValueTracker(...)`。简单的位置或颜色跟踪用 `add_updater`(便宜),只有对象的**结构或形状**需要每帧重建时才用 `always_redraw`(贵)。
  - 临时对象完成使命后:`FadeOut`、`Uncreate`、`ShrinkToCenter`。
- 默认时间参考(分镜明确要求别的节奏时再调整):

  | 场景 | run_time | 之后 |
  | --- | --- | --- |
  | 标题或引入出现 | 1.5s | `self.wait(1.0)` |
  | 关键公式揭示 | 2.0s | `self.wait(2.0)` |
  | 变换或形变 | 1.5s | `self.wait(1.5)` |
  | 辅助标签 | 0.8s | `self.wait(0.5)` |
  | FadeOut 清理 | 0.5s | `self.wait(0.3)` |
  | "恍然大悟"揭示 | 2.5s | `self.wait(3.0)` |

- 场景转场:每个场景以干净的退场结束 `self.play(FadeOut(Group(*self.mobjects)), run_time=0.5)` 然后 `self.wait(0.3)`;**不要硬切**。三种转场:干净断开(全部淡出,停顿)、携带锚点(保留一个锚点,其余淡出)、变换桥接(以一个形状结束,下一场景通过变换它来开始)。注意:这条与"不要为了降低密度擅自增加退场"并不冲突:**分镜里 `persistent_objects` 持续的对象,不要因为这条转场规则被清掉**。需要持续的锚点,用"携带锚点"形式,只淡出该退场的。
- 如果分镜叙述在不到 10 秒的场景里超过 20 个词,要降低叙述密度。
- 对重要动画加上 `self.add_subcaption(...)` 或 `subcaption=`,方便叙述同步。

### 10. 文字可读性

- `Text(...)` 和 `MarkupText(...)`:使用等宽字体(如 `Menlo`、`Courier New`、`DejaVu Sans Mono`),因为 Manim 的 Pango 渲染器对比例字体会有糟糕的字距。**中文文字例外**:用 `Microsoft YaHei`。
- `MathTex(...)` 和 `Tex(...)`:不适用等宽字体要求(它们是 LaTeX 渲染的)。检查构造器选择、LaTeX 是否有效、字号、颜色对比度和布局。
- **字号至少 18**。参考字号:标题 48、小标题 36、正文 30、标签 24、说明 20。
- 每个 `.to_edge()` 都要 `buff=0.5` 或更大,小于 0.5 有被截断的风险。
- 创建长文本后检查 `text.width > config.frame_width - 1.0`,是的话 `text.set_width(config.frame_width - 1.0)`。
- `MathTex` 和 `Tex` 默认是白色 `#FFFFFF`。放在浅色表面上时,要显式设深色,比如 `#111827`。
- 文字压在繁忙的几何上时,优先调整位置或用透明度拉开层次;只有文字不加背景框就看不清时才加背景框。
- 同时活跃的前景元素大约 6 到 8 个,短时可到 10 个。超过 12 个就要调暗、分组、缩放或让已完成的退场。

### 11. 代码卫生与常见渲染失败

这一节的每条都对应一种**运行时才会崩**的写法:

- **不要**对"可能为空的重绘结果"做动画(`Create`、`FadeOut`、`Transform`、`ReplacementTransform`)。
- 避免长期存在的 `always_redraw(lambda: thing if cond else VMobject())`,尤其是它之后还会被直接做动画时。
- 优先**稳定的基础 mobject 加样式控制**(`set_opacity`、`set_stroke`、`become`),而不是换成空占位符。
- 做清理动画前,先冻结或移除相关 updater,并确认目标非空、仍附着在预期的几何上。
- 做变换或淡出之前,确认动画目标已在场景里,且有几何点。
- **绝不**调用 `VMobject.set_points()`。用 `set_points_as_corners()` 或 `set_points_smoothly()`。裸 `set_points` 绕过 bezier 对齐,动画时会崩。
- `Transform(A, B)` 之后,变量 `A` 指向屏幕上的对象,**`B` 不在屏幕上**。之后还要引用 `B` 就用 `ReplacementTransform`。
- 替换可见的文字或 mobject 时,用 `ReplacementTransform(old, new)`,不要在旧内容上直接 `Write` 新内容而不先移除旧的。
- 不要对没加进场景的 mobject 做动画。
- updater 和动画会打架时,在 `self.play()` 之前 `mob.suspend_updating()`,之后 `mob.resume_updating()`。
- 集合类型:混合文字和图形用 `Group(...)`,矢量化的 mobject 用 `VGroup(...)`。
- LaTeX 用原始字符串(`r"..."`)。**原始字符串不能以单个反斜杠结尾**(`r"\"` 是语法错误)。
- 动画方法写 `mobject.animate.method(...)`,**不是** `mobject.animate.method = ...`(语法错误)。
- 优先稳定布局辅助(`arrange`、`next_to`、`align_to`、`to_edge`),不要到处散落硬编码坐标。
- 先创建对象,再定位,再样式,再动画。

### 12. 命名

- 所有 Python 标识符和对象名**只用 ASCII**。
- 对象 id 变成 Python 变量名时要简洁、不冗余(`kind` 已带类型):`river` 而不是 `line_river`,`A` 而不是 `pointA`。
- 单个大写字母可以用于几何点(`A`、`B`、`P`);复合名用 camelCase 或 snake_case。
- 不要用 Python 保留字(`class`、`def`、`lambda`、`for`、`if`、`in`、`is`、`not`、`None`、`True`、`False` 等),也不要用 Manim 内置类名(`Scene`、`Mobject`、`Line`、`Circle`、`Text` 等)作标识符。
- 变量名用描述性的 ASCII 名,源自分镜 id 或角色。

### 13. 只用手册里有的 API

[../references/manim-syntax-manual.md](../references/manim-syntax-manual.md) 是**权威白名单**。

- 只用手册里记录的类、函数、方法、参数、场景模式和代码形式。
- **绝不**发明 Manim API、猜测的辅助方法、不支持的关键字参数,或私有/内部的捷径。
- 手册没覆盖到的效果,用手册里有的 Manim 构造简化,不要猜语法。
- 代码里导入的外部库和别名(如 `import numpy as np`)是允许的,`np.array(...)`、`np.linalg.norm(...)` 不会被当作问题。
- 目标是 Manim Community Edition:`from manim import *`,命令行 `manim`。**不要**用 ManimGL 或 3Blue1Brown 的写法(`from manimlib import *`、`manimgl`)。

## 旁白

分镜里有任何动作带 `voiceover_text`,就需要旁白:

- 骨架用 `VoiceoverScene`,导入 `from manim_voiceover import VoiceoverScene` 和 `from mathvision_edge_tts import EdgeTTSService`,定义 `VOICEOVER_SPEED = 1.5`,在 `construct()` 开头调用 `self.set_speech_service(EdgeTTSService(voice="zh-CN-XiaoxiaoNeural", global_speed=VOICEOVER_SPEED))`。
- **不要**用 `GTTSService`,也不要导入 `manim_voiceover.services.gtts`。
- **不要机械地实现每一条 `voiceover_text`。** 像对待分镜元素一样**挑选**重要的:主要铺垫、概念转折、不显然的构造、重要揭示、对比或结论。省略会让动画冗长的常规旁白(简单的出场退场、等待、样式变化、显然的移动或标签)。
- 对挑选出的旁白节拍,用 `with self.voiceover(text="...") as tracker:` 包住对应的可见节拍:有动画的,让动画时长取 `tracker.duration`(除非分镜的时间给了更严的视觉约束);没有动画的,`self.wait(tracker.duration)`。
- **保持被选中的中文 `voiceover_text` 和中文可见对象内容原样**,除非为了可读性必须缩短。
- 分镜没有任何 `voiceover_text` 时,**不要**使用 `VoiceoverScene`、`EdgeTTSService` 或 `self.voiceover(...)`。

## 3D 题

`scene_mode` 是 `3d` 时:

- 使用 `ThreeDScene`,显式应用 `camera_plan`,并让固定叠加在屏幕空间里保持可读(`self.add_fixed_in_frame_mobjects(...)`)。
- 坐标系用 `ThreeDAxes`(骨架已经按 3D 生成)。
- 评审里 `three_d_scene_required` 是**强制**项:涉及 3D 对象或分镜要求 3D 舞台,必须用 `ThreeDScene`。

### 3D 加旁白

平台的静态骨架在有旁白时用的是 `VoiceoverScene`,而评审里的 `three_d_scene_required` 要求 3D 题的基类包含 `ThreeDScene`。两者同时出现时(3D 加旁白),**骨架给的基类可能过不了这条评审**。

**可以尝试**把基类写成 `class MainScene(VoiceoverScene, ThreeDScene):`:

- 我验证过这个类在 Python 里能定义(MRO 是 `VoiceoverScene → ThreeDScene → Scene`),能被平台的 3D 检测识别,`manim render` 也能跑通它的 `construct()`(3D 相机、3D 对象正常)。
- **没有验证的是语音合成这一步**:它需要联网访问 Edge TTS,所以带旁白的 3D 视频最终能不能出来,没有端到端验证过。

这是相对容易失败的组合。遇到时可以**先告诉用户**:选择去掉旁白,或者试一次渲染,失败了再退回。

## 你可以自己决定的事

- **逐场景写还是整体写。** 逐场景更稳。
- **哪些分镜对象要渲染。** 分镜对象是候选元素,不是清单。但不能破坏约束。
- **具体用哪个 Manim API 形式实现某个效果。** 只要在手册里,而且保住分镜的语义。
- **是否对代码做"智能检查"。** 见下一节。
- **什么时候停下来问用户。** 例如分镜里有无法用手册里的 API 实现的效果,问用户是简化还是放弃。
- **遇到环境问题时。** 不确定 Manim、LaTeX 是否可用,先用 `mv_env.py` 检查,不要先写代码。

## 写完之后:检查

平台里代码有一个**独立的检查步骤**(阶段 4 的"智能检查"),用户可以选择做或不做。你没有静态检查脚本,所以靠自己对照 [../checklists/code.md](../checklists/code.md) 逐项核对。

平台的检查分两层:

1. **静态分析**:确定性规则。有 `fail` 级别的发现,代码**不会**被送去让模型评审,而是直接进入修复。
2. **模型评审**:只有静态分析没有阻断性发现时,才做规则合规检查。每条规则三个严重度:**强制**(失败则阻断渲染)、**推荐**(失败产生修订指示但不阻断)、**建议**(仅供参考)。

**修复时的原则:**

- **只做最小的必要改动**。保留无关的代码、对象名、场景方法、字符串字面量、旁白文字、注释和格式。
- 返回**完整**的文件,不是补丁。
- **保留原来的基类**:原来是 `Scene` 就保持 `Scene`,是 `VoiceoverScene` 就保持,是 `ThreeDScene` 就保持。不要在修复时换基类。
- 已有旁白的代码,**不要把所有旁白块删掉**,而是修复出问题的旁白结构。
- **不要把教学产物换成一个更小的、不同的产物**(比如只剩标题的程序)。
- 不要为了迎合分镜而重新加回非必要的分镜元素。修复重叠、越界、拥挤时,优先删除、合并、调暗或简化非必要元素,再考虑移动关键的教学证据。

最多修几轮由你决定,平台默认最多 3 轮修复(评估 4 次、修复 3 次)。仍有问题时**如实告诉用户**。

## 完成的标准

见 [../checklists/code.md](../checklists/code.md)。最低限度:

- [ ] 有 `from manim import *`,有 `class MainScene(...)`,有 `def construct(`。
- [ ] 场景方法数 = 分镜场景数,`construct()` 按顺序调用它们。
- [ ] 所有世界坐标都走了坐标系辅助方法,没有裸屏幕坐标,没有裸半径。
- [ ] 衍生对象从源对象计算,会动的源对象配了持续跟随。
- [ ] 没有画分镜里没声明的可见对象。
- [ ] 没有 `opacity=` 传给构造器,没有 `set_points`,没有 `.animate.method =`。
- [ ] 只用了手册里的 API。
- [ ] 文字构造器与 `kind` 一致。
- [ ] 有旁白的才用 `VoiceoverScene`。

## 给用户看什么

- **代码摘要**:场景方法列表(`scene_1`……)和各自对应的分镜标题、总行数、基类(`Scene`、`ThreeDScene` 或带旁白的)。
- **关键片段**:骨架之外最能体现几何实现的一两段,比如动点的参数化运动、一个衍生对象的 `always_redraw`。
- **代码文件路径**:完整代码写到文件里,用户要时再展开全文。
- 如果做了检查,列出发现的问题、改了什么、剩余的问题。
- **如实说明没有被实现的分镜元素**,比如因为手册里没有对应 API 而简化掉的效果。

## 修改已有产物

用户提出修改意见时:把现有代码当作基线,返回**完整**的新代码,不返回补丁。保留已建立的场景方法、执行顺序和无关的教学行为;可以增加辅助方法或做较大的局部改动,但必须是为了解决具体问题。

如果修改意见其实是分镜层面的(比如"加一个场景"、"换一个讲法"),那应该回到阶段 3 改分镜,再重新生成代码,而不是只改代码。告诉用户你的判断。
