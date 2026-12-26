---
name: mathvision
description: 把一道数学题或一个数学概念做成教学产物:Manim 讲解视频,或可交互的 GeoGebra 几何图形。当用户想要"讲解动画"、"解题视频"、"把这道题做成动画/视频"、"可视化某个数学概念"、"可以拖动的几何图"时使用。流程:题目规范化 → 推理图 → 分镜 → 代码 → 渲染/验证与版面复核。你自己的模型负责每一步的创作和判断;本 skill 提供各阶段的经验手册、产物格式、检查清单,以及几个最小工具(环境检测、渲染或重放、几何复核)。
---

# MathVision:数学教学动画

你要把一道题或一个概念,做成一段讲清楚道理的动画。你是执行者,也是决策者:这份 skill 把一个成熟流水线里**积累下来的经验**交给你(各阶段该注意什么、容易错在哪、什么算好),并给你几个**自己做容易出错的小工具**。要不要按它的顺序、做多细、哪里回头重来,由你判断。

## 先选目标:视频还是交互图形

开始前**问用户一次**(平台里这是建任务时的选择):

| 目标 | 产物 | 适合 | 特点 |
| --- | --- | --- | --- |
| **Manim**(默认) | mp4 视频,可带中文旁白 | 要一段讲解视频 | 有时间轴、动画、旁白;需要 Manim、LaTeX、FFmpeg |
| **GeoGebra** | 一个 HTML 预览页,里面是**可拖动的交互图形** | 想让学习者自己拖点、看量怎么变 | **没有时间轴和旁白**;场景是可见性的切换;需要 Playwright 和浏览器;**打开成品需要联网** |

两个目标的阶段 1、2 完全一样;**从阶段 3 起分流**,下面的表里有两列。用户没说偏好,默认 Manim。用户想要的是"能拖动"的图,就推荐 GeoGebra。

## 推荐路径

五个阶段,每个阶段的产物是下一阶段的输入。进入某个阶段时再读它的 playbook,不要一次全读。

| # | 阶段 | 产出 | 手册 | 格式 | 检查清单 |
| --- | --- | --- | --- | --- | --- |
| 1 | 题目规范化 | `ProblemBundle`:题干、已知、所求、图形信息,以及 `input_mode`(概念/解题)和 `scene_mode`(2d/3d) | [playbooks/01-problem-normalization.md](playbooks/01-problem-normalization.md) | [formats/problem-bundle.md](formats/problem-bundle.md) | [checklists/problem-normalization.md](checklists/problem-normalization.md) |
| 2 | 推理图 | 教学节拍图:一串有依赖的讲解步骤。**节点数基本决定最终场景数** | [playbooks/02-reasoning-graph.md](playbooks/02-reasoning-graph.md) | [formats/knowledge-graph.md](formats/knowledge-graph.md) | [checklists/reasoning-graph.md](checklists/reasoning-graph.md) |
| 3 | 分镜 | `Narrative`:每个场景的对象、几何约束、动作(Manim 还有旁白)。**整条流水线的枢纽** | [playbooks/03-visual-storyboard.md](playbooks/03-visual-storyboard.md);**GeoGebra 再读** [03g](playbooks/03g-geogebra-storyboard.md) | [formats/narrative.md](formats/narrative.md) | [checklists/storyboard.md](checklists/storyboard.md);GeoGebra 加 03g 末尾的补充检查 |
| 4 | 代码生成 | Manim:完整可运行的程序 `scene.py`。GeoGebra:命令脚本 `figure.ggb` | Manim:[04](playbooks/04-code-generation.md)。GeoGebra:[04g](playbooks/04g-geogebra-code-generation.md)(**代替** 04) | [formats/code-result.md](formats/code-result.md) | Manim:[code.md](checklists/code.md)。GeoGebra:[code-geogebra.md](checklists/code-geogebra.md) |
| 5 | 渲染/验证与复核 | Manim:mp4 视频。GeoGebra:交互预览页 HTML。都带版面复核结果 | Manim:[05](playbooks/05-render-and-review.md)。GeoGebra:[05g](playbooks/05g-geogebra-verify-and-review.md)(**代替** 05) | [formats/render-result.md](formats/render-result.md) | Manim:[render.md](checklists/render.md)。GeoGebra:[render-geogebra.md](checklists/render-geogebra.md) |

前一阶段的产物是后一阶段**唯一**的依据:阶段 2 以后不再回头看用户的原始输入,所以阶段 1 要把含义固定下来。

按需读的长资料(**不要整份读进上下文**,用到哪段查哪段):

- [references/constraint-catalog.md](references/constraint-catalog.md):分镜里几何约束的完整目录(11 个域、48 种关系)。写分镜时按域查。
- [references/manim-skeleton.md](references/manim-skeleton.md):阶段 4 的静态代码骨架。
- [references/manim-syntax-manual.md](references/manim-syntax-manual.md):Manim 允许使用的 API 清单(约 1500 行)。写代码时按需搜索。
- [references/manim-style-reference.md](references/manim-style-reference.md):排版、配色、节奏的参考。
- [references/geogebra-syntax-manual.md](references/geogebra-syntax-manual.md):GeoGebra **命令白名单**手册(约 1100 行)。写 GeoGebra 脚本时按需搜索。
- [references/geogebra-style-reference.md](references/geogebra-style-reference.md):GeoGebra 的颜色和样式参考。

## 你有的自由

- **可以合并或拆分阶段。**简单的概念题,阶段 1 和 2 可以一口气做完;复杂的题可以把分镜分场景一个个设计。
- **可以回退。**渲染时发现版面挤不下,根子可能在分镜(一个场景塞了十几个同屏元素),就回去改分镜再重做代码,别在代码里硬挤。上游改了,下游要跟着重做;改之前告诉用户你打算重做哪些。
- **可以偏离手册。**手册写的是推荐做法和平台这样做的原因。你有更好的办法就用,但要知道偏离的代价(手册里一般写了)。
- **产物格式是契约,不是形式。**字段名和结构要照 format 文档写(它们与平台数据库里存的结构一致,将来要能直接入库),但里面的**内容**由你创作。

**不是你的负担的东西**:平台里的重试次数上限、版本指针、租约、状态机。你按需要决定做几轮,但要诚实交代做了几轮、结果怎样。

## 与用户的协作

1. **先问一次偏好**(简短):是"每个阶段做完停下来让我确认",还是"一路做完再给我看"?用户之后随时可以改。
2. **(只有 Manim)旁白要不要,在开始阶段 3 之前问**。旁白文字写在分镜里,到代码阶段才想起来问就晚了。要旁白会多出依赖(`edge-tts`、`sox`、联网),不要旁白则分镜里不写 `voiceover_text`。**GeoGebra 没有旁白,不要问。**
3. **每完成一个有意义的产物,就在对话里展示**,别等全做完。展示多少看用户关心什么:
   | 阶段 | 建议展示 |
   | --- | --- |
   | 1 | 你对题目和图形的理解(题干、已知、所求) |
   | 2 | 推理图(缩进列表或 Mermaid)和教学顺序 |
   | 3 | 分镜表:场景标题、目标、关键对象、旁白 |
   | 4 | 文件路径、场景方法列表(GeoGebra:场景段列表和可拖动的对象)、关键片段;全文按需展开 |
   | 5 | Manim:视频路径、时长、关键帧、剩余警告。GeoGebra:预览页路径(**提醒打开需要联网**)、每个场景的截图、哪些点能拖、剩余警告 |
4. **用户给了修改意见**,你自己判断影响哪些下游产物,告诉用户你打算重做什么。
5. **如实汇报。**有没解决的问题就说,不要假装通过;修了几轮、哪里没修好,都说。有 LaTeX 警告而视频仍然产出的,说。
6. **渲染环境不可用时,停下来问用户,不要自己换办法。**先用 `mv_env.py` 检查本机;不可用就停止任务,告诉用户缺什么、怎么装,并问用户能否接受其他方式生成(例如只交付代码、不出视频)。用户同意之前,不要擅自降级,也不要在缺工具的机器上反复改代码。
7. **运行你生成的 Python 之前**,第一次要让用户知道:渲染会在本机执行这份代码。只在工作区里运行。

视频能不能在对话里内联播放取决于你所在的环境,所以**始终给出本地路径**,并抽关键帧。

## 工具

都在 `scripts/` 下,用 Python 3.11+ 运行。**只报告,不决定。**

| 工具 | 做什么 | 什么时候用 |
| --- | --- | --- |
| `mv_env.py` | 检测机器能不能渲染,缺什么、怎么装 | 第一次渲染前;渲染失败怀疑是机器问题时 |
| `mv_render.py scene.py --out DIR` | 渲染一次(注入几何导出、超时、杀进程树、错误压缩与分类) | 每次想看结果时 |
| `mv_eval.py REPORT.json` | 读几何报告(Manim 和 GeoGebra 的都认),给出越界/重叠摘要;可按采样、按元素查看原始数据 | 渲染或重放成功之后 |
| `mv_ggb_render.py figure.ggb --out DIR` | **GeoGebra**:在无头浏览器里按顺序重放命令,产出交互预览页、逐命令报告、几何报告、截图、可拖动对象清单 | GeoGebra 的每次验证 |
| `mv_env.py --geogebra` | **GeoGebra**:检查 Playwright、浏览器、小程序缓存、网络 | GeoGebra 第一次验证前 |

渲染依赖 `requirements.txt` 里的包,外加系统里的 `ffmpeg`、LaTeX(含 `dvisvgm`)。**先跑 `mv_env.py`**,它会逐项说明缺什么、怎么装;**它不会替你安装任何东西**。

GeoGebra 的依赖不同:`requirements.txt` 里只有 `playwright` 这一个包与它有关(Manim 那些包用不着),另外需要一个能启动的浏览器(Chrome、Edge,或 `python -m playwright install chromium`)。**先跑 `mv_env.py --geogebra`**。

`scripts/` 里另外两个文件(`mathvision_geometry_export.py`、`mathvision_edge_tts.py`)是被渲染和生成的代码使用的辅助模块,你一般不需要直接读它们。

## 工作区

建议(不强制)把每次工作放在一个目录里,命名由你定:

```
mathvision-runs/<题目简称>/
├── 01-problem-bundle.json
├── 02-knowledge-graph.json
├── 03-narrative.json
├── 04-code-result.json      含完整 generated_code
├── 05-render-result.json
├── scene.py                 (Manim)与 04 里的 generated_code 一致
├── figure.ggb               (GeoGebra)命令脚本,与 04 里的 generated_code 一致
├── runs/attempt-N/          每次渲染/重放一个目录(视频或预览页、报告、几何报告、截图)
└── final/                   最终 mp4 和关键帧;或 GeoGebra 的预览页 HTML 和截图
```

- 修改产物就**另存新文件**(`03-narrative.v2.json`),不要覆盖,方便回退和对比。
- 进度靠读目录恢复:哪个文件存在、哪个更新,就知道做到哪一步。
- **字段名一律 snake_case**(`input_mode`、`start_node_id`、`generated_code`、`artifact_path` ……)。这和平台数据库里存的一致。
- 保持一致:`scene.py`(GeoGebra 是 `figure.ggb`)与 `04-code-result.json` 里的 `generated_code`、`05-render-result.json` 里的 `final_generated_code` 三者必须相同。
