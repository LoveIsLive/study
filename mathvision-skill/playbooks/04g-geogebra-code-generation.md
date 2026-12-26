# 阶段 4(GeoGebra):代码生成

> 目标是 GeoGebra 时读这份,**代替** [04-code-generation.md](04-code-generation.md)(那份只讲 Manim)。
> 提炼自平台的 `CodeGenerationPrompts`(GeoGebra 部分)、`CodeEvaluationPrompts`(GeoGebra 评审规则)、`SystemPrompts` 里的 GeoGebra 规则、`GeoGebraCodeUtils`(静态规则、默认视图、场景指令)、`GeoGebraValidationSupport`(命令白名单),以及 `CodeGenerationNode`(静态头部、逐场景拼装)。文中标了"已实测"的行为,是在本机用真实 GeoGebra 小程序验证过的。
> 产物格式见 [../formats/code-result.md](../formats/code-result.md) 末尾的 GeoGebra 一节;检查清单见 [../checklists/code-geogebra.md](../checklists/code-geogebra.md);命令白名单手册见 [../references/geogebra-syntax-manual.md](../references/geogebra-syntax-manual.md)。

## 这个阶段要解决什么

把分镜变成一份 **GeoGebra 命令脚本**:一行一条命令,由 GeoGebra 小程序按顺序执行,得到一个**可交互的几何图形**。

GeoGebra 和 Manim 是两种完全不同的介质,这一点决定了整个阶段怎么做:

| | Manim | GeoGebra |
| --- | --- | --- |
| 产物 | 一段 Python 程序,渲染成 mp4 | 一份命令脚本,在浏览器里变成交互图形 |
| 时间 | 有时间轴:动画、旁白、等待 | **没有时间轴**。所有对象一直存在于同一个construction里 |
| 场景 | 每个场景一个方法,顺序播放 | 场景只是**可见性的切换**:`show` / `hide` 哪些对象 |
| 标签 | 要显式建伴随文字对象 | 点、线、圆**自带原生标签**,不要另建 |
| 旁白 | 有 | **没有** |
| 动 | 动画 | 用户**拖动**点、滑块 |

所以这里没有"动画节奏""旁白""`wait`"这些东西。分镜里的 `actions` 要翻译成**构造顺序、可见性、高亮状态**,而不是字面的动画。

**交互性是这个介质的价值所在。** 分镜说一个点可以拖动,最后做出来它拖不动,就是严重的产物缺陷(见下面"交互性")。

## 输入

- 阶段 3 的 Narrative(执行规格)。
- 阶段 1 的 ProblemBundle(数学含义的权威)。
- `coordinate_bounds` 决定初始视图(见"视图")。

## 推荐做法:一份脚本,按场景分段

平台的做法:先生成一个**静态头部**(`# GeoGebra command script` 加 `SetCoordSystem(...)`,再加一行 `# Scene sequence: Scene 1: 标题 | Scene 2: 标题`),然后**逐场景**生成每个场景的命令块,最后把它们依次拼起来。每个场景块以注释行 `# Scene N: 标题` 开头。最后平台再追加**场景指令**(见下)。

你可以整体一次写完,但逐场景更稳:每个场景只关注自己的对象,而且能把"前面已经创建了什么"理清楚。

逐场景写时,每个场景需要看到:

| 上下文 | 内容 |
| --- | --- |
| 场景规格 | 这个场景的分镜(场景字段加补丁,合并后的完整对象状态,合并规则同 [04-code-generation.md](04-code-generation.md) 的"场景规格:合并补丁") |
| 运行时对象状态 | 前面场景已经创建了哪些对象;哪些现在可见,哪些已创建但当前不可见 |
| 约束摘要 | 本场景涉及的对象的结构化约束(含依赖对象的约束) |
| 视图 | 脚本开头已经有 `SetCoordSystem`,不要重写 |

**运行时对象状态的规则(GeoGebra 版):**已经创建过的 id(不管现在可见还是不可见),**沿用已有的 GeoGebra 对象名**,**不要再用同一个 id 另建一个对象**。GeoGebra 里对象是全局持久的,重新定义同名对象会覆盖前一个(见下面"名字冲突")。

## 脚本的形状

```geogebra
# GeoGebra command script
SetCoordSystem(-7.1, 7.1, -4, 4)
# Scene sequence: Scene 1: 三角形 | Scene 2: 动点

# Scene 1: 三角形
A = Point({-4, -1})
B = Point({4, -1})
C = Point({0, 3})
tri = Polygon(A, B, C)
SetColor(tri, "#1D4ED8")
SetFilling(tri, 0.15)

# Scene 2: 动点
seg = Segment(A, B)
P = Point(seg)
SetColor(P, "#DC2626")

# AUTOGEN_SCENE_BUTTONS_BEGIN
# @scene {"id":"scene_1","title":"三角形","show":["A","B","C","tri"],"hide":["seg","P"]}
# @scene {"id":"scene_2","title":"动点","show":["A","B","C","tri","seg","P"],"hide":[]}
# AUTOGEN_SCENE_BUTTONS_END
```

- **一行一条命令。**不能用分号把两条命令写在一行(平台把它当渲染阻断项)。
- 注释行以 `#` 或 `//` 开头,执行前被剥掉。**注释只能写在单独的行上。**
- 对要被引用、上色、设样式的对象,用 `名字 = 命令(...)` 的形式。
- 先构造,后样式:`Set...` 命令放在被引用的对象创建**之后**。

## 视图:`SetCoordSystem`

- 脚本里要有 `SetCoordSystem(x_min, x_max, y_min, y_max)`,数值取自分镜的 `coordinate_bounds`(平台就是这么做的:有 `coordinate_bounds` 时,头部的这一行直接由它生成,覆盖你写的)。没有时默认 `SetCoordSystem(-7, 7, -4, 4)`。
- **它是 GeoGebra 的"初始视图契约"**:重要的几何、标签、文字要**严格落在这个窗口内**并留出余量。恰好压在边界上算越界。
- 不要用一个大得多的窗口来"塞下"对象:那样普通大小的坐标会显得又小又挤。要让主体占宽度的大约 45% 到 80%、高度的 35% 到 75%。窗口不合适就缩放或铺开构造本身,或者回去改分镜的坐标范围。
- 分镜的大数值要保留,通过坐标系显示,不要改写成屏幕位置。
- 手册里还建议把重要几何控制在大约 x∈[-6.5, 6.5]、y∈[-3.5, 3.5] 内。

### 提示:窗口宽高比和画布不一致时,图形可能变形

平台的预览画布是 960×540(宽高比约 1.78)。`SetCoordSystem` 会把窗口拉伸到画布上,所以窗口宽高比和画布差得远时,x 和 y 的缩放不一样,**圆可能显得像椭圆,相等的长度看起来不相等**。

- 平台的默认窗口 `SetCoordSystem(-7, 7, -4, 4)`(宽高比 1.75)接近画布。**窗口以分镜的 `coordinate_bounds` 为准,不要为了这个提示去改它。**
- 如果分镜的范围是接近正方形的(比如 `(-6, 6, -6, 6)`),可以**试试**把 x 的跨度放宽(例如 x 跨度约为 y 跨度的 1.78 倍),或者把这个情况告诉用户:几何题里圆变椭圆是明显的问题。
- `mv_ggb_render.py` 会在宽高比偏离画布超过 10% 时给出一条 `warnings`,看图时也留意圆是不是圆的。

## 核心规则

### 1. 点怎么写:这是整个阶段最重要的一条

**规则以手册为准:**坐标点用 `Point({x, y})`;可拖动的受约束点用 `Point(path)` 或 `PointIn(region)`;`Point(path, 参数)` 是固定参数的点,不是可拖点;不写 `A = (1, 2)` 这种裸坐标赋值(手册的 "Forbidden Syntax")。

| 想要的点 | 写法 |
| --- | --- |
| 固定的点 | `A = Point({x, y})`,有需要再 `SetFixed(A, true)` |
| 在路径上、可以拖 | `P = Point(path)` |
| 在路径上的某个固定位置 | `P = Point(path, 0.25)`(不可拖) |
| 在区域里、可以拖 | `P = PointIn(region)` |
| 由别的对象决定 | `Midpoint(...)`、`Intersect(...)`、`Reflect(...)` 等 |

**提示:这些写法可能和你预期的"能不能拖"不一致。**在真实的 GeoGebra 小程序里用鼠标逐个拖过(并用 `isMoveable` 核对)的结果:

- `Point(path)`、`PointIn(region)`:能拖。
- `Point({x, y})`:**拖不动**,单独加 `SetFixed(点, false)` 也没用。手册里"自由点"的例子 `freePoint = Point({3, 1})` 同样拖不动。
- `Point(path, 0.25)`、`Midpoint`、`Intersect`、`Reflect`:拖不动(符合预期)。
- 裸坐标 `A = (x, y)`:能拖,但手册把它列为禁止写法。
- 用滑块当坐标(`(sx, sy)`)得到的点拖不动,要靠滑块来动。

所以分镜要求"可拖动"、而你按手册写成 `Point({x, y})` 时,**交互很可能丢了**。可以这样处理:

1. **优先把点约束到某个对象上**(线、线段、射线、圆、多边形边界用 `Point(path)`,区域用 `PointIn(region)`)。这既合手册,又保住交互,而且动点在数学上通常本来就该有轨迹。
2. 分镜确实要一个**不受约束的自由拖动点**:这时按手册写不出能拖的点。**可以先问用户**:是改成约束点,还是接受裸坐标写法 `A = (x, y)`(手册不推荐)。
3. 无论怎么选,验证后用 `mv_ggb_render.py` 报告里的 `draggable` 核对一遍:分镜要求可拖的点在不在里面。

其他:

- 不要用 `PointOn(...)`:不在手册里。
- 不要写 `Point(line, x, y)` 之类猜出来的重载。
- 对要受范围限制的可拖动点,先建一个有边界的路径(`Segment`、`Ray`、受限路径或滑块定义域),再 `Point(path)`。
- `Point(path, 滑块)` 是滑块驱动,不是直接拖点;分镜明确要滑块控制、且滑块可见可用时才用。

### 2. 衍生几何必须从源对象算出来

交点、反射点、中点、垂足、平行线、垂线、连接线段、角标记……**用 GeoGebra 的原生构造命令**从源对象得到,**不要写成固定坐标**。源对象一拖动,衍生的就自动跟着变,这是 GeoGebra 相对于画图最大的优势。

- 有 `intersection_of`、`reflection_across`、`midpoint_of`、`projection_onto`、`connects_points`、`line_through_points`、`ray_from_to`、`angle_between`、`right_angle_at`、`arc_sweep` 约束的对象:用对应的原生命令。
- `lies_on` / `moves_on_object`:点必须**始终**在支撑对象上。用 `Point(path)` 或 `PointIn(region)`,不要用自由坐标。
- `on_side_of` / `same_side_of` / `opposite_side_of`:构造的位置要保持声明的侧,不要在没有"在线上"约束时放在边界上。
- **`notes_for_codegen` 的每一条都要落实**:有具体范围、端点、可见性、样式、布局指令的,要在命令里精确体现。
- 分镜里的 `placement` 是**初始视觉状态**的参考:对独立坐标和非推导的约束对象,用它定初始位置;为了版面安全可以调整,但**绝不能为了贴合坐标而破坏依赖**。
- 初始位置不能破坏约束:约束点要选一个**初始就在目标位置附近、或在要求范围内**的构造。

### 3. 角、弧、直角标记

分镜里的 `angle_between`、`right_angle_at`、`arc_sweep` 是**语义的来源**:保住标记/弧、顶点或圆心、**有序的边界**、扇形/方向和侧。

- 选一个文档里有的 `Angle` 形式,最能保住这些 refs 的那个。**不要偏好**丢掉顶点或扇形语义的形式(基于线的、基于向量的、三点的、辅助对象的)。
- 优先复用分镜里已声明的边界对象。需要辅助射线、线、点时,要从声明的顶点和边界 refs **推导**,不要造无关的代理对象。
- 例如分镜写"P 点处 AP 与 l 的夹角":先确认 AP 和 l **都真的经过 P**,再用它们构造角。
- **不要为了迎合某个 Angle 写法,在已有线上造辅助点或重复线**。

### 4. 只建分镜声明过的东西

和 Manim 一样:学习者看得见的对象**必须来自分镜声明的 id**。不能创造分镜没写的标签、说明文字、公式、标记、辅助叠加、辅助几何。分镜对象是候选元素,可以省略、合并,只要不破坏约束。

- **后台辅助对象**(为了计算或为了用某个命令而必须有的)允许,但**必须不可见**,不要给它们设样式让它们显示。
- 辅助对象越少越好:当一个现成的对象已经保住了顶点、侧、扇形、依赖语义,就**直接引用它**,不要为了某个语法形式另造一个。
- **已创建的对象不要重建**:运行时对象状态里有的 id,沿用。

### 5. 标签:用原生标签,不要另建文字对象

- GeoGebra 的点、线、圆、多边形**自带标签**。分镜里一个对象叫 `A`、`l`、`c`、`AB`,就用**它自己**当可见标签。
- **不要**为几何名字另建 `Text` 对象(没有 `A` 加 `aLabel` 这种配对)。分镜里若出现这种冗余的"几何加标签"配对,**保留几何,丢掉多余的标签对象**。
- 只有这些才建独立的 `Text`:覆盖层说明、公式、计数器、标题、解释性标注,以及与对象原生标签含义**不同**的文字。
- 要换标签文字:`SetCaption(对象, "文字")`;要显示/隐藏标签:`ShowLabel(对象, true/false)`;标签样式:`SetLabelMode(对象, 数字)`。对应分镜 `style.label_visible`。
- 不要引用 `style.label_visible` 作为"另建标签对象"的理由。

### 6. 样式:只做分镜明确写了的

- 颜色用**十六进制字符串**:`SetColor(对象, "#1D4ED8")`。**不要用命名颜色**,**不要用 `SetColor(对象, 255, 0, 0)` 这种 RGB 数字形式**(平台手册把它列在"Forbidden Syntax"里)。
- 样式映射:`color`/`stroke_color` → `SetColor`;`fill_color`/`fill_opacity` → `SetFilling`(0 到 1);`stroke_width` → `SetLineThickness`;`line_style` → `SetLineStyle`;`point_size` → `SetPointSize`;`point_style` → `SetPointStyle`;`decoration` → `SetDecoration`;`label_visible` → `ShowLabel`;`z_index` → `SetLayer`;`stroke_opacity` → `SetLineOpacity`。
- 不要凭一般的视觉原则自己加透明度、线宽、强调。
- **GeoGebra 背景默认白色 `#FFFFFF`**:
  - 非文字前景色与白色的对比度要 ≥ 3.0。
  - 文字、标题、公式、标签、标注与它自己背景的对比度要 ≥ 4.5;没有定义背景时按 `#FFFFFF` 算。
  - 颜色按**概念**分配,同一概念在整个脚本里同一种颜色。
- 样式命令放在对象创建之后。

### 7. 文字

- `Text("内容", (x, y))` 或 `Text("内容", 锚点对象)`。**可见的中文要保持中文**,命令名用英文,后台标识符用 ASCII。
- 公式文字用 `FormulaText(...)`。
- **全角标点是渲染阻断项(平台的静态规则)**:`，；：。！？（）【】《》""''` 这些字符**在脚本里任何位置都不行,包括引号里的中文文字**(平台的静态规则对整份脚本做匹配)。已实测:引号里的全角逗号 GeoGebra 本身能接受,但平台的静态规则会把它当成阻断项,在渲染之前就要求修复。所以**在命令的引号字符串里也用半角标点**(`,` `;` `:` `.` `!` `?` `(` `)`),中文汉字本身没有问题。
- 文字的位置是它的**锚点**(左下角)。**没有宽度和高度**:GeoGebra 的几何报告里文字没有包围盒(见阶段 5)。所以要靠自己估算:一个汉字大约占 0.3 到 0.4 个坐标单位宽(在默认 14 宽的视图里),别把长文字放到靠右的位置。
- 不要写 `SetFontSize(...)` 或 `BackgroundBox(...)`:不在白名单里,没有单条命令的替代。要"带背景框的文字",用手册里 "Text Card with Background Box" 那一节的做法(多边形加 `SetFilling` 加 `SetColor` 加 `Text`)。

### 8. 命名

- **GeoGebra 原生数学风格**:**点以大写字母开头**(`A`、`P_1`),**向量以小写字母开头**(`v`、`u`),线、圆等其他对象可以小写开头(`l`、`c`、`tri`)。下标用 `_`,撇号用 `'`。
- 简洁不冗余:`l` 而不是 `lineL`,`c` 而不是 `circleC`。`kind` 已经带了类型。
- 把分镜里 ASCII 拼写的 id 翻译成 GeoGebra 原生名字:
  - 末尾的 `prime` → 撇号:`<base>prime` → `<base>'`
  - 末尾的 `star` → 星号下标:`<base>star` → `<base>_{*}`
  - 末尾的数字 → 下标:`<base><digits>` → `<base>_{<digits>}`
  - 末尾像 `opt`、`max`、`min`、`avg` 这类数学修饰词 → 下标:`<base>_{<modifier>}`
  - 分镜里已经用了 `B'`、`P_{opt}` 这种原生名字就**原样保留**。
- **不要用保留名**作对象名:`x`、`y`、`z`、`xAxis`、`yAxis`、`zAxis`、`e`、`i`、`pi`、`sin`、`cos`、`tan`、`exp`、`log`、`ln`、`abs`、`sqrt`、`floor`、`ceil`、`round`、`random`、`arg`、`gamma`、`beta`、`sec`、`csc`、`cot`。
- 分镜里的 id 是生成名字的来源,**保留这些 id**;必须引入辅助名字时用简洁的驼峰或数学风格。

### 9. 提示:自动命名的对象可能被你的名字覆盖

`Polygon(A, B, C)` 会**自动创建三条边**,GeoGebra 按对边命名为 `a`、`b`、`c`。之后如果你又定义一个同名对象:

```geogebra
tri = Polygon(A, B, C)
c = Circle(A, 2)       # 可能覆盖掉 tri 的一条边,连 tri 本身也会消失
```

在真实小程序里试过:这样写之后 `tri`、`a`、`b` 都不在了,但命令全部返回成功;后面对 `tri` 的 `SetColor(tri, ...)` 之类也返回成功,只是作用在不存在的对象上。**重放不会报错,所以这类问题只能自己留意。**

可以这样避免:

- 用了 `Polygon` 之后,自己的对象**避开** `a`、`b`、`c`(以及 `a_1`、`b_1`、`d`、`e` 等)这类单字母名字,改用 `circ`、`lineL`、`ray1`。
- 报告的 `warnings` 里会提示"这条 `Set...` 命令的目标在脚本跑完后不存在",看到就回头检查是不是名字被覆盖了。

### 10. 场景指令:`# @scene`

GeoGebra 没有时间轴,场景是**对象可见性的切换**,在预览页里表现为一排场景按钮。靠一种元数据注释声明:

```
# AUTOGEN_SCENE_BUTTONS_BEGIN
# @scene {"id":"scene_1","title":"三角形","show":["A","B","C","tri"],"hide":["P"]}
# @scene {"id":"scene_2","title":"动点","show":["A","B","C","tri","P"],"hide":[]}
# AUTOGEN_SCENE_BUTTONS_END
```

- 每个 `# @scene` 的 JSON **只能有四个字段**:`id`、`title`、`show`、`hide`。**不要**加 `setValue`、`commands`、`actions`、`state`、`sceneState` 之类的额外字段。
- `show` / `hide` 里写的是**对象名**。
- 场景指令是**元数据注释,不是 GeoGebra 命令**:执行时被剥掉,只供预览页的按钮用。
- 平台会自动生成:对每个场景,可见集合 = (持续对象 ∪ 进入对象) − 退场对象;`show` 是可见集合,`hide` 是**其余所有曾经出现过的对象**。场景没有可见对象就不生成。你写的 `# @scene` 行优先,平台只在你没写时才自己生成。
- 平台的做法:再次生成时先**剥掉旧的** `AUTOGEN_SCENE_BUTTONS` 块再追加新的。
- **预览页在第一个场景加载后默认应用 `scene_1` 的 `show`/`hide`**:所以初始画面是**第一个场景**的状态,不是所有对象的叠加。
- 场景之间的推进,靠**可见性和已有对象的变化**表达(而不是新增对象)。这和 Manim 里"优先变换已有对象"是同一个原则。

## 交互性(阻断项)

**GeoGebra 的产物是交互图形**。分镜里凡是有 `moves_on_object`、`moves_along_range`、`slider_driven`、`follows_path`,或明确说可拖动/可移动的对象,必须保住"直接交互"的能力:

- **失败**:一个可拖动的点被写成 `Point(path, 数值常量)`、`Point({x, y})` 加固定、`Intersect(...)`、`Reflect(...)`、`Midpoint(...)`,或任何别的静态/依赖构造,导致不能直接拖动。
- **失败**:对分镜说应该可动的对象做了 `SetFixed(对象, true)`。
- `Point(path, 滑块)` 是**滑块驱动**,不是直接拖点。**只有**分镜明确要滑块控制、且滑块可见可用时才接受。
- 范围限制要编码进构造本身:有边界的线段、射线、受限路径、滑块定义域。
- **平台把丢失的交互性当成阻断问题,不是外观警告。**
- 反过来:分镜里**固定**的点,没有依赖时,定义成独立锚点并 `SetFixed(点, true)`,除非分镜明确要拖。

渲染之后用 `mv_ggb_render.py` 的 `draggable` 字段**核对**:它列出了真的能拖的对象(用 GeoGebra 自己的 `isMoveable`)。分镜要求可拖的点却不在这个列表里,就是交互性失败。

## 命令白名单

平台把手册当**权威白名单**:**只用手册里有的命令和语法形式**,不要发明别名、工具名、猜出来的重载、简写赋值、没有文档的命令。

- 脚本里有手册没有的命令:换成有的等价物,或者去掉那个不被支持的装饰,**保住构造本身**。
- 一个不被支持的命令在提供某种视觉效果(字号、背景框、卡片):**用已有命令的组合重新表达**这个效果,不要直接去掉。
- 不要把分镜 `notes_for_codegen` 里出现的具体命令名当作要求,除非它们在手册里;用文档里有的命令**通用地**实现。
- 白名单(按组)在 `scripts/ggb/documented_commands.json`,约 250 个命令。常用:
  - **构造**:`Point`、`PointIn`、`Vector`、`Line`、`Segment`、`Ray`、`Circle`、`Polygon`、`RigidPolygon`、`Slider`、`Translate`、`Rotate`、`Reflect`、`Dilate`、`Midpoint`、`Intersect`、`Center`、`Distance`、`Length`、`Area`
  - **几何扩展**:`AngleBisector`、`Angle`、`Polyline`、`PerpendicularLine`、`PerpendicularBisector`、`Incircle`、`Locus` ……
  - **脚本**:`SetColor`、`SetLineThickness`、`SetLineStyle`、`SetPointSize`、`SetPointStyle`、`SetFilling`、`SetDecoration`、`ShowLabel`、`SetLabelMode`、`SetCaption`、`SetFixed`、`SetLayer`、`SetVisibleInView`、`SetConditionToShowObject`、`ShowAxes`、`ShowGrid`、`SetCoordSystem`、`SetValue`、`StartAnimation`、`ZoomIn`、`ZoomOut` ……
- 用 `Polygon(...)` 画三角形、矩形、正多边形。**不要用** `Triangle(...)`、`Rectangle(...)`、`RegularPolygon(...)`(不存在)。
- 用 `Point({x, y})` 建坐标点,不写 `A = (1, 2)`(手册禁止;可拖动的问题见上面"点怎么写")。
- 用 `pi` 而不是 Unicode 的 π;用数值弧度而不是度数符号。
- 优先用常见、稳定的 GeoGebra Classic 命令,不要用冷僻的技巧。

## 3D

分镜要求 3D 视图或构造用了 3D 对象时,脚本应设置合适的 3D 视图和相机朝向,让构造在默认渲染状态下可见可读。**第一版 `mv_ggb_render.py` 只导出 2D 图形视图的几何和截图,没有对 3D 视图做过验证**,遇到 3D 题,如实告诉用户这一点。

## 你可以自己决定的事

- **逐场景写还是整体写。**
- **哪些分镜对象要渲染。**分镜对象是候选元素。但不能破坏约束和交互性。
- **用哪个文档里的命令形式实现某个效果。**只要在白名单里并保住语义。
- **是否做检查。**见下。
- **什么时候停下来问用户。**例如分镜要一个"可自由拖动的点",而又没有可约束的对象(见"点怎么写"的实测陷阱);或者分镜里有无法用白名单命令实现的效果。
- **遇到环境问题时。**先用 `mv_env.py --geogebra` 检查,不要先写代码。

## 写完之后:检查

对照 [../checklists/code-geogebra.md](../checklists/code-geogebra.md)。平台的检查分两层:

1. **静态分析**(确定性):命令非空;**没有全角标点**;**没有一行多条命令**。这两条是**渲染阻断项**。另外有一条**警告**:命令不在白名单里。
2. **模型评审**:每条规则三个严重度。**强制**(失败则阻断渲染):`storyboard_contract_compliance`、`geometry_consistency`、`geogebra_interactivity`、`object_identity`、`viewport_contract`、`geogebra_syntax`、`teaching_evidence`;**推荐**:`visibility_progression`、`layout_and_readability`、`supported_equivalence`、`minimize_helpers`、`geogebra_3d_viewport`。

**修复时的原则**(和 Manim 相同):最小必要改动;返回完整脚本;**不要把教学产物换成一个更小、不同的产物**;不要为了迎合分镜重新加回非必要元素,修重叠、越界、拥挤时优先删除、合并、调暗或简化非必要元素。保住中文可见文字、英文命令名。

**平台会拒绝的修复结果**(拒绝时不采用,也不消耗"应用修复"次数):

- 有渲染阻断项(全角标点、一行多条命令、空脚本);
- **场景指令被删掉了**,或**场景指令的顺序变了**;
- 代码被大幅缩水:非空行不到原来的 20%(原来至少 40 行)**并且**可执行命令也不到原来的 25%(原来至少 20 条)——两者同时成立才拒绝,只缩水其中一项只是警告。

修完要自己核对这几条。

## 写成文件

工作区里除了 `04-code-result.json`,**还要写一份 `figure.ggb`**:内容就是 `generated_code`(纯文本命令脚本,不要带 ``` 围栏)。`mv_ggb_render.py` 读的是文件,不是 JSON。改脚本时改 `figure.ggb`,再同步回 `04-code-result.json`(以及 `scene_entries`),两者必须一致。

## 完成的标准

见 [../checklists/code-geogebra.md](../checklists/code-geogebra.md)。最低限度:

- [ ] 有 `SetCoordSystem`,窗口宽高比接近 1.78,取自分镜 `coordinate_bounds`。
- [ ] 一行一条命令,没有全角标点,没有分号并列。
- [ ] 只用白名单里的命令。
- [ ] 衍生对象用原生命令从源对象构造,没有写死坐标。
- [ ] 分镜要求可拖动的点,真的可拖(`Point(path)` / `PointIn(region)`)。
- [ ] 没有画分镜里没声明的可见对象;几何名字用原生标签,没有伴随文字对象。
- [ ] 颜色是十六进制字符串;样式命令在对象创建之后。
- [ ] 没有用 `Polygon` 之后又被自己的单字母名字覆盖。
- [ ] 有 `# @scene` 指令,字段只有 `id`、`title`、`show`、`hide`。

## 给用户看什么

- **脚本摘要**:场景列表和各自对应的分镜标题、命令条数、可拖动的对象有哪些。
- **关键片段**:体现交互的一两段,比如一个动点的 `Point(path)`、一个衍生对象的构造。
- **脚本文件路径**。
- 如果做了检查,列出发现的问题、改了什么、剩余的问题。
- **如实说明没有被实现的分镜元素和失去的交互**,比如因为没有合规写法而无法拖动的自由点。

## 修改已有产物

同 [04-code-generation.md](04-code-generation.md) 的"修改已有产物":把现有脚本当作基线,返回**完整**的新脚本,保留已建立的场景段和场景指令。修改意见其实是分镜层面的,就回阶段 3。
