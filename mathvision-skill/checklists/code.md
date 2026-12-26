# 代码检查清单

自检用。平台里分两层:**静态分析**(确定性规则,由代码检查)和**模型评审**(判断性规则)。你没有脚本,所以逐项对照。发现问题就改,改完再核对一遍。

每项标了严重度,沿用平台的分级:

- **[阻断]**:会让渲染失败或语义错误。平台里静态分析的 `fail` 和评审的"强制"项都算,**不通过就不要进入渲染**。
- **[推荐]**:影响质量和可读性,不阻断,但应该修。
- **[建议]**:仅供参考。

## A. 结构(静态,确定性)

- [ ] **[阻断]** 代码非空。
- [ ] **[阻断]** 有 `from manim import ...`(字面上包含 `from manim import`)。
- [ ] **[阻断]** 有继承了某个 `...Scene` 的类,**类名是 `MainScene`**。
  - 判断:`class MainScene(` 后面的基类列表里有一个以 `Scene` 结尾的名字。
- [ ] **[阻断]** 有 `def construct(` 方法。
- [ ] **[阻断]** 场景方法数 = 分镜场景数;`construct()` 里按顺序调用 `self.scene_1()` ……。
- [ ] **[阻断]** 没有残留的 `# __SCENE_METHODS__` 占位行。
- [ ] **[阻断]** 每个被 `construct()` 调用的 `self.scene_N()` 都有对应的 `def scene_N(self):`。

## B. 会在运行时崩的写法(静态,确定性)

这几条平台作为"渲染前阻断项"检查,因为它们**一定**出错:

- [ ] **[阻断]** 没有 `.animate.方法名 = ...`。必须是 `mobject.animate.方法名(...)`。
  - 判断:搜 `.animate.` 后面跟标识符再跟 `=`。
- [ ] **[阻断]** 没有以单个反斜杠结尾的原始字符串。`r"\"` 是语法错误。
  - 判断:搜 `r"` 开头、以 `\"` 结尾的字符串字面量。

这几条平台在静态分析里判 `fail`。注意"渲染前阻断"和"静态 fail"是两套:渲染前阻断只包含 A 节的结构问题和上面两条;下面这几条是静态分析的 `fail`,它们会让代码**跳过模型评审、直接进入修复**,但**不会**在渲染前被拦下(渲染器实际报错之后才会触发渲染修复):

- [ ] **[阻断]** 没有硬编码的 MathTex 子对象下标,形如 `formula[0][3:5]`。
  - 判断:搜 `标识符[数字][数字:数字]`。要匹配变换,用 `{{...}}` 或 `substrings_to_isolate`。
- [ ] **[阻断]** 没有 `.set_points(` 调用。用 `set_points_as_corners()` 或 `set_points_smoothly()`。
- [ ] **[阻断]** 没有把 `opacity=` 当关键字传给构造器。
  - 判断:搜 `Line(`、`Arc(`、`Dot(`、`Circle(`、`DashedLine(`、`Arrow(`、`Text(`、`MathTex(`、`VGroup(`、`Circumscribe(`、`Indicate(` 等调用的括号里是否有 `opacity=`。**注意括号可能跨行**。`fill_opacity=`、`stroke_opacity=` 不在此列(它们是文档里的关键字)。

## C. 坐标比例契约(静态,仅当用了平台骨架时)

检测到骨架(同时出现 `self._mv_x_range`、`self._mv_y_range`、`self._mv_axes`)时,平台会核对:

- [ ] **[阻断]** 有 `self._mv_unit_scale = min(scale_candidates)`。
- [ ] **[阻断]** 共享坐标系传了 `x_length=self._mv_x_length` 和 `y_length=self._mv_y_length`。
- [ ] **[阻断]** 保留了 `def world_radius(self, radius):`。
- [ ] **[阻断]** 保留了 `def world_circle(self, x, y, radius, **kwargs):` 和 `def world_arc(self, x, y, radius, start_angle=0.0, angle=TAU, **kwargs):`。
- [ ] **[阻断]** 共享坐标系没有写成裸数字的轴长,形如 `x_length=10`。
- [ ] **[阻断]** 没有给 `Circle(` / `Arc(` 的 `radius=` 传裸数字(分镜的世界半径必须经过 `self.world_radius(...)`、`self.world_circle(...)` 或 `self.world_arc(...)`)。
  - 判断:搜 `Circle(` 或 `Arc(` 同一行里 `radius=` 后面直接是数字。

**这一节的意思是:骨架不要动。** 直接用 [../references/manim-skeleton.md](../references/manim-skeleton.md) 的模板,这一节就自动通过。

## D. 文档里的 API(静态,警告级)

平台把它当**警告**,不阻断。但评审会据此给出修订指示。

- [ ] **[推荐]** 没有手册里没有的 `对象.方法_名(...)` 调用。
  - **平台的检查范围很具体**:只检查**名字里含下划线**的实例方法(如 `move_to`、`set_stroke`、`to_edge`)。不含下划线的单词方法(`scale`、`shift`、`copy`、`rotate`)太通用,不检查。
  - 判断:逐个对照 [../references/manim-syntax-manual.md](../references/manim-syntax-manual.md) 里记录的方法。平台的白名单里有 77 个含下划线的方法名,源自手册的代码块。
  - **例外**:通过 `import` 引入的外部库及其别名(如 `np`)不算,`np.array(...)`、`np.linalg.norm(...)` 没问题;`self`、`config` 之类内置接收者不检查。
- [ ] **[推荐]** `Text(...)` 的内容是数学(应该用 `MathTex`);`Tex(...)` 的内容是数学模式(应该用 `MathTex`);`MathTex(...)` 的内容是普通句子(应该用 `Text`)。
  - 例外:中文或自然语言里只夹着一个短符号标签(`P₀`、`B′`、`A_1`)的,仍然是 `Text`。

## E. 与分镜的一致性(评审,强制)

- [ ] **[阻断] `storyboard_contract_compliance`**:保住了分镜的硬约束(`constraints`、`notes_for_codegen`、场景顺序、连续性)。
  - **不能创造分镜里没声明的、学习者看得见的对象**:点标签、线标签、说明文字、公式徽章、辅助叠加、角标签、辅助几何。**一个都不能有。**
  - 判断:列出代码里所有会显示在屏幕上的对象,逐个对到分镜里的某个 id。对不上的就是越权创造的。
  - 分镜对象是候选元素:**省略、合并、调暗是允许的**,只要不破坏约束和动作目标语义。
  - 没有 `style.label_visible` 被当作创建标签的理由。
  - 每个 `notes_for_codegen` 条目都落实了:有具体的范围、端点、时长、可见性、生命周期、变换、颜色或布局指令的,代码里要**精确体现**,不能换成"看起来差不多的自由运动"。
- [ ] **[阻断] `geometry_consistency`**:几何在代码里自洽,并且保住了分镜的硬几何或依赖要求。
  - 对有 `intersection_of`、`reflection_across`、`midpoint_of`、`projection_onto`、`connects_points`、`line_through_points`、`ray_from_to`、`angle_between`、`right_angle_at`、`arc_sweep` 的对象:**自己从约束的 refs 算一遍预期几何**,或者确认原生 Manim 构造在算。数值坐标只有在源几何固定、且与推导关系一致时才可接受。以下情况判失败:与推导不一致;源对象在动而它是过期的;直接抄了场景的 `placement` 而丢了依赖语义;无视 `notes_for_codegen` 里明确的运动、范围或端点。
  - `moves_on_object` / `lies_on`:对象必须**始终**在支撑对象上,且不能超出 `range`。用了 `.shift()`、`.move_to()` 或自由坐标让它可能离开支撑对象,就判失败。应当用 `always_redraw`、参数化跟踪或夹紧的参数运动。
  - `on_side_of` / `same_side_of` / `opposite_side_of`:放置必须保持声明的侧;放在了错误一侧,或在没有"在线上"约束时放在了边界上,判失败。
- [ ] **[阻断] `angle_and_attachment`**:角、直角、弧标记使用真正声明的顶点或锚点和有序边界,需要时显式写了 `quadrant`、`other_angle`、方向;附着在移动对象上的标签用了 updater 或 `always_redraw(...)`。
  - 特别要判失败的:角弧画在了错的一侧、标签附着在错的点或线段上、括号跨了错的表达式、高亮指向了错的目标。
- [ ] **[阻断] `continuity_and_identity`**:该保持的对象跨场景保持稳定,优先用变换和改样式而不是不必要的重画,临时标注在节拍结束后清理。
  - 判断:所有对象经 `register_object` 登记、用 `get_object` 取;没有用 `self.mobjects[...]` 下标取语义对象;已创建过的 id 没有被重新构造。
- [ ] **[阻断] `manim_coordinate_mapping`**:有 `coordinate_bounds` 时,世界坐标几何都走了统一比例尺的坐标系。
  - 点用了 `self.world_point(...)` / `self.c2p(...)` / `axes.c2p(...)`。
  - 圆、弧、半径、括号等度量长度经过 `self.world_radius(...)`、`self.world_circle(...)`、`self.world_arc(...)`。
  - **失败的写法**:`Dot([x, y, 0])`、`Line([x1, y1, 0], [x2, y2, 0])`、`.move_to([x, y, 0])`(用于世界坐标几何);非均匀的 `x_length`/`y_length`;把世界半径直接传给 `Circle(radius=...)` 或 `Arc(radius=...)`。
  - 屏幕坐标只允许用于固定叠加、标题、相机或界面位置和其他非分镜几何元素。
- [ ] **[阻断] `manim_code_hygiene`**:只用文档里的 Manim API,动画目标稳定,没有"可能为空的 `always_redraw` 结果"被拿去做动画。
- [ ] **[阻断] `three_d_scene_required`**:代码创建了 3D 对象,或分镜要求 3D 舞台(`scene_mode` 是 `3d`)时,基类包含 `ThreeDScene`。
  - 判断:`class MainScene(...)` 的括号里出现 `ThreeDScene`。带旁白的 3D 题,写成 `(VoiceoverScene, ThreeDScene)`。
  - 3D 对象的标志:`ThreeDAxes`、`Dot3D`、`Surface`、`Sphere`、`Cube`、`Prism`、`Cone`、`Cylinder`、`Arrow3D`、`Line3D`、`Torus`、`ParametricSurface` 等。

## F. 质量(评审,推荐)

- [ ] **[推荐] `layout_api_usage`**:用了合适的布局 API(`.arrange()`、`.next_to()`、`.to_edge()` 且 `buff >= 0.5`),保持一个清晰的焦点,避免代码层面就能看出来的持续拥挤。
  - 同时可见的前景元素大约 6 到 8 个;超过 12 个就必须调暗、分组、缩放或让已完成的退场。
  - 这些数量是**启发式**:有分阶段、调暗、分组、清理或停顿来保持画面可读,就不算失败。
- [ ] **[推荐] `text_readability`**:
  - `Text(...)` 用了可读字体;中文文字用 `Microsoft YaHei`;
  - 屏幕上文字 `font_size >= 18`;
  - `.to_edge()` 的 `buff >= 0.5`;
  - 长文本限制了宽度(`text.width > config.frame_width - 1.0` 时 `set_width`);
  - 浅色背景上的 `MathTex` 设了深色文字(`#111827` 之类)。
  - **不要求** `MathTex(...)`、`Tex(...)` 用等宽字体。
- [ ] **[推荐] `pacing_and_narration`**:重要揭示有留白 `self.wait(...)`(重要公式之后至少 `self.wait(2.0)`);分镜有 `voiceover_text` 时,重要节拍有 `with self.voiceover(text=...) as tracker:` 同步,或 `self.add_subcaption(...)` / `subcaption=`。
  - 保住有效的 `VoiceoverScene`、`EdgeTTSService`、`self.voiceover(...)` 和中文旁白字符串;旧的 `GTTSService` 要迁移成 `EdgeTTSService`。
- [ ] **[推荐] `supported_equivalence`**:用手册里有的替代实现是可以的,只要保住整体教学意图;只有替代让代码不连贯、有误导或不受支持时才算失败。
- [ ] **[推荐] `minimize_helpers`**:不要为了迎合某个 API 形式而创建辅助点、辅助线(比如为了角标记在已有线上造代理点,或为角和弧的测量造重复的线或射线),当分镜里已有的 refs 已经保住了顶点、有序边界、侧、扇形和依赖语义时。**不要偏好某个会丢掉声明的标记语义的 Angle/Arc API 形式**。

## G. 文字与样式

- [ ] 文字构造器与分镜 `kind` 一致:`equation` → `MathTex`,`text` → `Text`。
- [ ] 简洁标签逐字渲染(`B′` 就是 `B′`,不是 `反射点B′`)。
- [ ] 中文保持中文,没有被翻译。
- [ ] 颜色是 6 位十六进制(`ManimColor("#3498DB")` 或 `"#3498DB"`),没有 Manim 命名颜色常量(`BLUE`、`RED`……)。
- [ ] 样式只在分镜明确写了的地方应用,没有凭一般视觉原则自己加不透明度、线宽、强调。
- [ ] 透明度经由文档里的 setter(`set_opacity`、`set_stroke(..., opacity=)`、`set_stroke_opacity`、`set_fill(..., opacity=)`),没有传给构造器。
- [ ] 后端辅助变量(用于计算、分组)没有被显示、标注或动画。

## H. 命名

- [ ] 所有 Python 标识符是 ASCII。
- [ ] 标识符简洁不冗余(`A` 而不是 `pointA`)。
- [ ] 没有用 Python 保留字或 Manim 内置类名(`Scene`、`Mobject`、`Line`、`Circle`、`Text`)当变量名。

## I. 旁白与基类

- [ ] **分镜有 `voiceover_text`** → 基类是 `VoiceoverScene`(或 3D 时 `(VoiceoverScene, ThreeDScene)`),有 `from manim_voiceover import VoiceoverScene` 和 `from mathvision_edge_tts import EdgeTTSService`,有 `VOICEOVER_SPEED = 1.5`,`construct()` 开头有 `self.set_speech_service(EdgeTTSService(voice="zh-CN-XiaoxiaoNeural", global_speed=VOICEOVER_SPEED))`。
- [ ] **没有 `voiceover_text`** → **不用** `VoiceoverScene`、`EdgeTTSService`、`self.voiceover(...)`。
- [ ] **没有 `GTTSService`**,也没有导入 `manim_voiceover.services.gtts`。
- [ ] 旁白节拍**经过挑选**,没有机械地实现每一条 `voiceover_text`。
- [ ] 被选中的旁白:有动画的用 `run_time=tracker.duration`;没动画的用 `self.wait(tracker.duration)`。

## 评审的输出格式

如果你要像平台那样记录评审结果,每条规则这样记:

```json
{
  "rule_id": "geometry_consistency",
  "requirement": "几何自洽并保住分镜的硬依赖",
  "status": "pass",
  "severity": "mandatory",
  "evidence": "具体的代码证据和分镜对应处;not_applicable 时说明为什么不适用"
}
```

- `status`:`pass`、`warn`、`fail`、`not_applicable`。
- `severity`:`mandatory`、`recommended`、`advisory`,照清单里该规则标的严重度写。
- `approved_for_render`:**只有所有强制项都是 `pass` 或 `not_applicable`,且没有阻断问题时才是 `true`**。
- 每个强制项的 `fail` 必须有对应的阻断问题和修订指示。
- 只有强制项的失败阻断渲染;推荐和建议项的失败只产生修订指示。
- 手册白名单类的发现(`api_whitelist_warning`)是**警告**:记 `warn`,不进阻断问题,不能仅因它们把 `approved_for_render` 设为 `false`。
- 只有静态分析报了 `fail`、代码明显不能执行,或用了文档里明说无效的形式、直接破坏运行时正确性或视觉意图,才对 API 或语法问题判 `fail`。

这个格式不是强制的。如果你只是自己核对,不需要写出这个 JSON。要写出结果文件(为第二期入库做准备)时,字段名用 snake_case。

## 检查之后

- 发现问题,**直接改**,改完再核对一遍。
- 平台默认评估最多 4 次、修复最多 3 次。仍有强制项失败时,**如实告诉用户**,由用户决定是继续渲染还是继续修。
- 修复时:最小必要改动;返回完整文件;**保留原来的基类**;已有旁白就修复旁白结构而不是全部删掉;不要把教学产物换成更小的、不同的产物。
- 修复完要**自己核对下面几条**。平台会**拒绝**违反它们的修复结果(拒绝时不采用这份修复,也不消耗"应用修复"的次数,会继续重试):
  - 修复后的代码有**渲染阻断项**(A 节的结构问题,或 B 节前两条:`.animate.方法 =`、以单个反斜杠结尾的原始字符串);
  - **已生成的场景方法被删掉**了;
  - `construct()` 不再调用原来的某个场景方法,或**改变了场景的执行顺序**;
  - 原来有 `self.voiceover(...)` 块,修复后**一个都没有了**;
  - 代码被**大幅缩水**:非空行不到原来的 20%(原来至少 80 行)**并且**动画行为调用(`self.play/add/remove/wait/voiceover/add_subcaption`)也不到原来的 25%(原来至少 10 次)。两者**同时**成立才拒绝,只缩水其中一项只是警告。
  - 以下情况只是**警告**,不拒绝:`MainScene` 的基类变了;新增了场景方法。但前者仍然应该避免(见 playbook:保留原来的基类)。
- 修复完还要确认没有破坏骨架契约(C 节)。
