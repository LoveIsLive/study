# 阶段 5:渲染与复核(render_result)

> 提炼自平台的 `RenderFixPrompts`、`SceneEvaluationPrompts`、`CodeFixPrompts`、`SystemPrompts` 里的修复公共规则,以及 `RenderNode`、`SceneEvaluationNode`、`RenderResultStageExecutor`(循环与预算)、`ErrorSummarizer`(错误分类)。
> 产物格式见 [../formats/render-result.md](../formats/render-result.md);检查清单见 [../checklists/render.md](../checklists/render.md)。
> **这份只讲 Manim。**目标是 GeoGebra 时读 [05g-geogebra-verify-and-review.md](05g-geogebra-verify-and-review.md)。

## 这个阶段要解决什么

把阶段 4 的 `scene.py` 变成**一个真的能播放的 mp4**,并确认画面没有明显的版面问题(越界、文字叠在一起)。

它和前面四个阶段不一样:前四个阶段是"写东西",这一步是"跑起来,看结果,改,再跑"。你的工作主要是**读证据、判断原因、做最小的修改**。

分两件事,可以分开做,也可以连着做:

1. **渲染到成功**:代码能跑完并产出视频。失败就读报错、修代码、再渲染。
2. **版面复核**:视频产出后,用几何报告检查每一帧采样里的元素有没有越界、重叠;有就修、再渲染、再查。

平台里这是两次独立运行:第一次只管渲染成功,成功就停;第二次(质量复核)才做版面评估和修复。**版面问题不影响"渲染成功"**:复核之后仍有问题,平台保留已经渲染成功的视频,把剩余问题记成警告。你也应该这样:有视频比没有强,剩余的问题如实告诉用户。

## 你有的工具

| 工具 | 做什么 | 什么时候用 |
| --- | --- | --- |
| `scripts/mv_env.py` | 检测机器能不能渲染,缺什么、怎么装 | 第一次渲染前;渲染失败怀疑是机器问题时 |
| `scripts/mv_render.py` | 渲染一次,返回 JSON 报告 | 每次想看结果时 |
| `scripts/mv_eval.py` | 读几何报告,给出版面问题摘要;支持按样本、按元素查看原始数据 | 渲染成功之后 |

三个都**只报告,不做决定**:不改代码、不重试、不判断下一步。决定是你的。

### mv_env.py

```
python scripts/mv_env.py            # 人读的报告
python scripts/mv_env.py --json
python scripts/mv_env.py --deep     # 真的渲染一个小场景,证明整条工具链可用
```

缺 `manim`、`ffmpeg`、`latex`、`dvisvgm` 会导致**任何**渲染失败(LaTeX 只在用了 `MathTex`/`Tex` 时才用到)。缺中文字体不会报错,只会让中文渲染成方块,**只能看画面才发现**。旁白需要的库、`sox` 和能访问微软语音服务的网络,只有分镜里有旁白时才需要。

**缺东西时**:告诉用户缺什么、怎么装,问是否先停在"代码已生成"。不要在没有工具的机器上反复修代码。

### mv_render.py

```
python scripts/mv_render.py scene.py --out runs/attempt-1
python scripts/mv_render.py scene.py --out runs/attempt-2 --quality medium
python scripts/mv_render.py scene.py --out runs/attempt-3 --no-geometry   # 不需要版面数据时更快
```

它做的是自己写既啰嗦又容易错的那部分:

- 把你的脚本**复制**到 `--out/scene_render.py` 再追加几何导出钩子,**你的文件不会被改**;
- 启动 `manim render`,强制 UTF-8,有旁白时自动加 `--disable_caching`;
- 出现致命 Python 错误时**立刻杀掉整个进程树**(Manim 否则会继续跑很久);超时也杀;
- 超时按代码规模估算:`max(10, 代码行数/120 + 2×场景数)` 分钟,可用 `--timeout` 覆盖;
- 找到产出的 mp4 和几何报告;
- 把失败分成 `error_type: "code"` 或 `"environment"`,并压缩出一段可读的错误。

主要字段:`success`、`error_type`、`category`、`error`(压缩后的签名加你代码里的出错行加 LaTeX 上下文)、`full_traceback`(完整的,需要时再看)、`missing_tools`、`video_path`、`geometry_path`、`warnings`。完整字段见 [../formats/render-result.md](../formats/render-result.md)。

每次尝试放进**不同的 `--out` 目录**,这样前一次的报告和视频还在,方便对比。

### mv_eval.py

```
python scripts/mv_eval.py runs/attempt-1/07_manim_geometry.json            # 摘要
python scripts/mv_eval.py runs/attempt-1/07_manim_geometry.json --all      # 连非阻断的观察一起列
python scripts/mv_eval.py REPORT --samples                                 # 每个采样一行
python scripts/mv_eval.py REPORT --elements                                # 每个元素一行
python scripts/mv_eval.py REPORT --sample sample-0007                      # 某个采样里所有元素的包围盒
python scripts/mv_eval.py REPORT --element lbl_A                           # 某个元素的完整原始数据
python scripts/mv_eval.py REPORT --schema                                  # 报告里每个字段是什么意思
```

**完整的几何报告很大**(每个元素约 2.4 KB,一份多场景的报告轻松过 MB),**不要整份读进上下文**。从摘要开始;摘要把"同一个问题出现在很多采样里"合并成一条,并告诉你它出现在哪个场景方法、第一次出现在哪个采样。需要细节时,用 `--sample`/`--element` 只取一小片;再需要,报告就是普通 JSON,你可以自己按路径读任意片段。**用多深由你定**。

退出码:0 没有阻断问题,1 有,2 用法错误。

### 它和平台的判定不完全一样

`mv_eval.py` 移植了平台 `SceneEvaluationNode` 的规则和阈值(下一节),但有一处**有意不同**:对圆和弧,平台用 `shape_hints.arc_center ± radius` 重新算边界;而 Manim 的 `arc_center` 在 `move_to()`/`shift()` 之后不会更新,所以对被移动过的圆,平台的判定**可能和屏幕上实际的位置不一致**(多出重叠、或漏掉越界)。`mv_eval.py` 用报告里的 `screen_bounds`(屏幕上实际的位置),发现两者不一致时会在"Notes"里说。**以屏幕上实际看到的为准。**

## 平台的版面规则(mv_eval.py 已实现,你需要知道才能判断修不修)

采样:几何导出钩子**不是逐帧取样**,只在几个关键时刻取:元素即将被移除之前(`pre_removal`)、有元素从画面消失时(`visibility_removed_N`)、以及**整个 `MainScene` 渲染结束时**(`scene_final`,注意是整份动画的结尾,不是每个场景方法的结尾)。每个采样里列出当时可见的所有元素,带 `screen_bounds`。

**这意味着:一个只存在于两次移除之间的版面问题可能根本没被取到样。**例如一段动画里从头到尾没有任何东西被移除,报告里就只有结尾那一个采样;这时它只能说明"最后一帧"的版面,中间帧里的问题它看不见。所以抽帧自己看一眼,仍然有价值。

| 问题 | 条件 | 严重度 |
| --- | --- | --- |
| `OFFSCREEN` | 元素的包围盒碰到或越过帧边缘,超出量大于 0.03 | 阻断 |
| `TEXT_TEXT_OVERLAP` | 两个文字元素重叠(面积 ≥ 0.015 且 ≥ 较小者的 8%) | 阻断 |
| `TEXT_GEOMETRY_OVERLAP` | 文字和几何重叠,并且几何**真的穿过**文字的框(不只是包围盒相交) | 阻断 |
| `GEOMETRY_GEOMETRY_OVERLAP` | 两个几何元素重叠(只有其中至少一个是文字时才检查重叠,所以这条很少出现) | 阻断 |
| `UNDERFILLED_VIEW` | 至少 3 个元素,可见内容占帧宽 < 25% **并且**占帧高 < 20% | 阻断 |
| `TEXT_ATTACHED_TO_OWN_OBJECT` | 标签和它所属的对象重叠(同一"家族"名) | 提示 |
| `GEOMETRIC_LINE_INTERSECTION` | 两条线按构造相交 | 提示 |
| `SAME_FAMILY_CONTACT` | 同一家族的元素接触 | 提示 |
| `OPTIMAL_POINT_ALIGNMENT` | `P` 和 `P*` 故意重合 | 提示 |

不检查的:点和线的接触、同一对象的子对象之间(同一个 `top_level_stable_id`)、两个零面积同类对象。

**这些是启发式。** 平台自己也给问题标了 `likely_false_positive`。读到一条报告,先想想它是不是真的伤害观看:一个小标签压在它标注的线段端点上通常没问题;两段文字叠在一起一定有问题。**不要为了让报告变绿去破坏画面。**

## 渲染失败怎么处理

### 第一步:是机器的问题还是代码的问题

看 `error_type`。

- **`environment`**:缺工具、权限、内存、网络(旁白)。**改代码没有用。**停下,告诉用户缺什么、怎么装。平台也是这样:环境错误不进入修复。
  - 缺 LaTeX 时 Manim 不会写"latex not found",而是从 subprocess 里抛 `FileNotFoundError`。`mv_render.py` 会结合"LaTeX 是否在 PATH 上"和"代码是否用了 `MathTex`"来判断,结果在 `missing_tools`。
- **`code`**:读 `category`。

| category | 常见原因 | 方向 |
| --- | --- | --- |
| `SYNTAX` | 缩进、括号、字符串 | 直接按行号改 |
| `NAME_RESOLUTION` | `NameError`/`AttributeError`:用了没定义的名字、不存在的方法 | 对照手册;检查是不是跨场景方法用了 `self.xxx` 存的对象 |
| `TYPE_VALUE` | `TypeError`/`ValueError`:参数名错(如 `opacity=`)、LaTeX 无法编译会表现成 `ValueError` | 对照手册 |
| `LATEX_COMPILE_FAILURE` | 公式 LaTeX 写错;中文放进了 `MathTex` | 看 `error` 里的 LaTeX 上下文;文字用 `Text`、公式用 `MathTex` |
| `EMPTY_REDRAW_TARGET` | 对空的 `always_redraw` 结果做动画 | 用稳定的基础对象加 `set_opacity` |
| `INDEX_KEY` | 列表/字典下标 | 常是靠下标取对象 |
| `MANIM_API_MISUSE` | 用了手册里没有的 API | 换成手册里有的 |
| `OTHER` | 看完整 traceback | |

**一个陷阱:渲染"成功"不等于公式正确。**LaTeX 编译失败有时 Manim 仍然退出码 0 并产出视频(公式可能缺失)。`mv_render.py` 在这种情况下会在 `warnings` 里写"stdout 里有 LaTeX 报错"。**有这条警告就要认真对待**:成功的视频里可能少了公式。

### 第二步:修,而且要修对地方

平台的原则,直接沿用:

- **先修第一个引起错误的原因**,再检查同样写法的其他地方。Manim 的报错常常是一连串后果,最早的那个才是原因。
- **审视整份文件**。报告指出的是一处,同样的结构问题可能在别处还有(例如一个 `Text` 写错了,整份文件里所有 `Text(`/`Tex(`/`MathTex(` 都值得扫一遍)。
- **最小必要改动**,返回**完整文件**。
- 用手册里有的 API。不确定就简化,或照文件里已有的写法。
- **保留**:`class MainScene(...)` 的**基类原样不变**(不要在 `Scene`、`VoiceoverScene`、`ThreeDScene` 之间切换)、场景类名、场景方法及其顺序、旁白结构(导入、`set_speech_service`、`self.voiceover(...)`)、中文字符串。
- **不要把教学产物换成一个更小的、不同的产物。**为了让它跑起来把整个场景删光不叫修复。
- 分镜是参考而不是圣旨:修运行错误时,可以为了可靠性简化实现,只要整体仍自洽、仍表达同一个教学意图。分镜里的 `coordinate_bounds` 仍然是坐标范围的权威:**内容超出范围时,优先加宽范围,不要改写分镜坐标。**

修好的代码要通过 [../checklists/code.md](../checklists/code.md) 的"修复完要自己核对"那几条,尤其是:没有删掉已有的场景方法、没有改变执行顺序、没有把旁白全部删掉、没有大幅缩水。平台会拒绝这类修复结果。

### 预算

平台:渲染修复最多 **10 次**;超时只在 stderr 里有 traceback 时才请求修复(没有 traceback 的超时多半是代码太重或机器慢,不是某一处错误)。**这是平台的安全阀,不是你的规则**。但"连续修了很多次还在同一个错上打转"是个信号:停一下,回头想想是不是上游的问题(分镜对象缺失?骨架被动过?)或者环境问题,必要时问用户。

## 渲染成功之后:版面复核

### 先自己看一下

`mv_render.py` 成功只说明代码跑完了。有视频就至少抽一两帧看看(如果你能看图):画面是否空、文字是否是方块(缺中文字体)、公式是否缺失。这些**几何报告发现不了**。

### 然后跑 mv_eval.py

从摘要开始。读每一条阻断问题,问三个问题:

1. **真的伤害观看吗?**(见上面"启发式")
2. **它只在采样的那一刻存在,还是从元素出现起就一直存在?**报告可能只取了结尾那一帧,但问题很可能在元素创建时就有了。**追到元素第一次被创建、定位、附着或更新的地方修,而不是只修采样那一帧。**
3. **这个元素是推导出来的吗?**交点、反射点、中点、垂足、角标记之类。是的话**不要把报告里的坐标抄进去当固定值**,那会破坏依赖。要改上游对象、整个受约束的组、相机或布局,或附着表达式,让依赖仍然成立。

### 修的顺序和方法(来自平台的版面修复规则)

- **越界**:**先扩大坐标系的范围**(`Axes`/`NumberPlane` 的 `x_range`/`y_range`),对象放置继续通过 `axes.c2p(...)`。保持 x、y 单位在屏幕上**同一比例**,分镜里的半径、度量长度也经同一个比例转换(`self.world_radius(...)` 等)。只有对固定叠加元素,或扩大范围会让画面稀疏得看不清时,才用平移、居中、统一缩放。**不要**先把分镜坐标改写成 Manim 屏幕坐标。
- **重叠**:只通过文字、叠加层的版面调整解决:间距、分组、居中,或对受约束的组统一缩放。**不要靠挪动推导出的几何点来避开文字。**
- **不要在场景末尾的 `wait` 前加一个一次性的移动动画**来"修"持久标签的位置,除非问题确实只存在于只在最后一幕出现的对象。持久的标签、点、线、推导对象,要修它们**初始的**位置、`next_to` 方向、updater、组变换、相机取景,或上游几何。
- **偏稀疏**(`UNDERFILLED_VIEW`):统一缩放或铺开构造,别让内容缩在一角。
- **优先清理**临时标注和过期叠加,而不是用不透明卡片盖住。保留给叠加层和关键结论一块可读的空白区域。
- 分镜的 `safe_area_plan` 和 `layout_goal` 是可用的提示。
- 保持已经实现的反射、对称、交点、等距、锚点跟随**彼此一致**。
- **移除、合并、调暗非必要元素,优先于挪动必要的教学证据。**不要为了"匹配分镜"把非必要元素加回来。
- **审视整份文件**里类似的版面问题,而不只是被报告的那几个元素。
- 顺手纠正你发现的**几何附着语义错误**,尤其是画在错误一侧、或脱离了真实顶点的角标记。
- 只用现有代码里已有的、或常用稳定的布局 API:`move_to`、`next_to`、`to_edge`、`to_corner`、`align_to`、`arrange`、`VGroup`、`Group`、`scale`、`shift`、`set_z_index`、`set_opacity`、`set_stroke`、`set_fill`、`FadeIn`、`FadeOut`、`Transform`、`ReplacementTransform`、`Create`、`Write`、`Axes.c2p(...)`。**不要发明新 API、猜参数、做大改写。**
- 保留旁白结构和中文字符串。`MainScene` 基类原样不变。

改完**重新渲染**再 `mv_eval.py`:修复可能引入新问题,也可能把渲染弄坏。

### 预算与收尾

平台的版面修复最多 **5 次**。用完后仍有问题:**保留已经渲染成功的视频**,把剩余问题记成警告,不再继续。如果某次版面修复让渲染失败了,**退回到最近一次成功渲染的视频**,不要因此丢掉成果。

没改动能解决的问题(修了没变化、或你判断是假阳性):停下来,**如实告诉用户**:哪些问题还在、为什么没修、视频在哪。不要假装通过。

### 你也可以不走这条路

- 用户只想快速看一眼:渲染成功就给他,说明"没做版面复核"。
- 版面问题很多、且集中在一个场景:改那个场景的代码,而不是逐条修。
- 版面问题源于分镜(比如一个场景塞了十几个同屏元素):回到阶段 3 改分镜,再重做阶段 4、5。这比在代码里硬挤更对。
- 阈值你不同意:`mv_eval.py` 只是报告,你可以读原始采样自己判断。

## 产物

写 `05-render-result.json`(格式见 [../formats/render-result.md](../formats/render-result.md))。最终的 mp4 复制进 `final/`。

改过代码就要**同步回 `scene.py` 和 `04-code-result.json`**:最终能渲染的版本才是真正的代码产物。平台里这叫"最终代码回写"(`final_code_writeback`):渲染阶段修好的代码会写回阶段 4 的产物,这样下游看到的是真正跑通的代码。

## 向用户展示

- 视频的本地路径、时长、大小。
- 抽几帧关键帧(开头、每个场景末尾、最复杂的一帧)的路径,或直接贴图。**始终给出本地路径**,因为能否内联播放取决于你所在的环境。
- 渲染了几轮、修了什么(一两句话)。
- **剩余的问题和警告**(LaTeX 警告、没修掉的版面问题、没做的检查)。
- 缺环境时:缺什么、怎么装、代码在哪。

## 常见错误

- 渲染失败就盲目重试,而不读错误。
- 把环境问题当代码问题反复改。
- 把阻断问题当成必须清零的指标,为此破坏画面。
- 只修采样那一帧,不修产生问题的初始位置。
- 版面修复时把推导出的点改成了固定坐标。
- 把整份几何报告读进上下文。
- 修复后没有重新渲染就宣布完成。
- 改了 `scene.py` 却没有同步 `04-code-result.json`。
- 渲染"成功"但 `warnings` 里有 LaTeX 报错,没有告诉用户。
