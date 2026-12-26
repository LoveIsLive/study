# RenderResult(渲染产物)格式

阶段 5 的产物,写成 `05-render-result.json`。**字段名是 snake_case。**平台把它存在阶段结果的 `render_result` 与 `scene_evaluation` 下面。下面先讲 Manim;GeoGebra 见最后一节。

`mv_render.py` 的 JSON 报告是**你的原料**,不是这份产物本身:你读它,然后整理成下面的格式。

## 完整示例

```jsonc
{
  "render_result": {
    "success": true,
    "final_generated_code": "from manim import *\n…最终能渲染的完整代码…",
    "scene_name": "MainScene",
    "output_target": "manim",
    "artifact_type": "mp4",
    "video_path": "final/MainScene.mp4",
    "artifact_path": "final/MainScene.mp4",
    "attempts": 3,
    "last_error": null,
    "tool_calls": 2,
    "execution_time_seconds": 41.7
  },
  "scene_evaluation": {
    "evaluated": true,
    "approved": false,
    "revision_triggered": true,
    "revision_attempts": 2,
    "render_success": true,
    "scene_name": "MainScene",
    "gate_reason": "Layout issues remain after 5 fix attempts; final rendered artifact retained",
    "sample_count": 14,
    "issue_sample_count": 1,
    "total_issue_count": 2,
    "overlap_issue_count": 1,
    "offscreen_issue_count": 1,
    "blocking_issue_count": 1,
    "tool_calls": 0,
    "execution_time_seconds": 0.0,
    "samples": [ /* 见下 */ ]
  },
  "success": true,
  "render_success": true,
  "scene_evaluation_approved": false,
  "scene_evaluation_warning": true,
  "artifact_path": "final/MainScene.mp4",
  "artifact_type": "mp4"
}
```

## `render_result`

| 字段 | 说明 |
| --- | --- |
| `success` | 是否渲染出了视频 |
| `final_generated_code` | 最终渲染所用的完整代码。**就是 `scene.py` 的内容** |
| `scene_name` | `MainScene` |
| `output_target` | `manim` |
| `artifact_type` | `mp4` |
| `video_path`、`artifact_path` | 视频路径。平台里渲染完成后会被换成存储路径;你本地就写工作区里的相对路径,两者相同即可 |
| `attempts` | 渲染尝试了几次(含成功那次) |
| `last_error` | 最后一次失败的错误文本;成功就 `null` |
| `tool_calls` | 渲染修复调用了几次模型。你写你实际修了几轮 |
| `execution_time_seconds` | 最后一次渲染的耗时,取自 `mv_render.py` 的 `elapsed_seconds` |
| `geometry_path` | 几何报告路径。**平台落库前会清成 `null`**(它是渲染时的临时文件)。你本地可以保留路径,方便复查 |

平台还有几个上传相关的字段(`storage_artifact_path`、`artifact_receipt`、`local_artifact_path`、`artifact_file_name`、`artifact_mime_type`)。**第一版本地模式不写**,留给第二期入库。

## `scene_evaluation`

没做版面复核就**省略整个对象**,不要写一个全是 0 的假对象。

| 字段 | 说明 |
| --- | --- |
| `evaluated` | 版面评估是否真的执行了(没有几何报告就是 `false`) |
| `approved` | **没有阻断问题**才是 `true`。没评估到就是 `false` |
| `revision_triggered` | 是否因为版面问题改过代码 |
| `revision_attempts` | 改了几轮 |
| `render_success` | 评估所依据的那次渲染是否成功 |
| `scene_name` | `MainScene` |
| `gate_reason` | 一句话:通过了,或为什么没通过 |
| `sample_count`、`issue_sample_count` | 采样总数、有问题的采样数 |
| `total_issue_count`、`blocking_issue_count` | 问题总数、其中阻断的 |
| `overlap_issue_count`、`offscreen_issue_count` | 分类计数 |
| `samples` | 逐采样的问题明细;**只列有问题的采样**,最多约 12 个 |

这些计数可以直接从 `mv_eval.py --json` 的输出得到:`samples` → `sample_count`,`samples_with_issues` → `issue_sample_count`,`blocking_issues` → `blocking_issue_count`,`total_observations` → `total_issue_count`。

### `samples[]`

```json
{
  "sample_id": "sample-0003",
  "play_index": 7,
  "sample_role": "scene_final",
  "trigger": "scene_final",
  "scene_method": "scene_2",
  "source_code": "self.wait(0.2)",
  "element_count": 12,
  "has_issues": true,
  "issue_count": 2,
  "overlap_issue_count": 1,
  "offscreen_issue_count": 1,
  "blocking_issue_count": 1,
  "issues": [
    {
      "type": "offscreen",
      "severity": "blocking",
      "reason_code": "OFFSCREEN",
      "message": "c [Circle] extends outside the frame (right by 0.689)",
      "likely_false_positive": false,
      "recommended_action": "expand the Axes x_range/y_range first",
      "primary_element": { "stable_id": "mob-0003", "semantic_name": "c", "class_name": "Circle", "sample_role": "scene_final",
                           "bounds": { "min": [5.8, -1.0, 0.0], "max": [7.8, 1.0, 0.0] } },
      "secondary_element": null,
      "overflow": { "left": 0.0, "right": 0.689, "top": 0.0, "bottom": 0.0 },
      "intersection_area": null,
      "intersection_bounds": null
    }
  ]
}
```

- `type`:`overflow` 类写 `offscreen`;重叠写 `overlap`;稀疏写 `underfilled_view`。
- `severity`:`blocking`、`warning`、`info`。
- `reason_code`:`OFFSCREEN`、`TEXT_TEXT_OVERLAP`、`TEXT_GEOMETRY_OVERLAP`、`GEOMETRY_GEOMETRY_OVERLAP`、`UNDERFILLED_VIEW`、`TEXT_ATTACHED_TO_OWN_OBJECT`、`GEOMETRIC_LINE_INTERSECTION`、`SAME_FAMILY_CONTACT`、`OPTIMAL_POINT_ALIGNMENT`。
- `likely_false_positive`:你的判断。`mv_eval.py` 不给这个字段。
- `overflow`:越界时才有;`intersection_area`、`intersection_bounds`:重叠时才有。
- `primary_element`/`secondary_element`:`bounds.min/max` 是 `[x, y, z]`。

`mv_eval.py` 的输出字段名和这里**不完全相同**(它为了好读做了合并和重命名,例如 `element` 对应 `primary_element.semantic_name`)。落盘时按这份格式整理。如果这些逐条明细你觉得没必要整理,**只写计数和 `gate_reason` 也可以**,`samples` 留空数组;第二期入库时前端主要用的就是计数、`approved` 和 `gate_reason`。

## 顶层的汇总字段

| 字段 | 说明 |
| --- | --- |
| `success` | 阶段成功 = 有一个成功渲染的视频(`render_success`)。**版面问题不影响它** |
| `render_success` | 同上 |
| `scene_evaluation_approved` | 版面复核通过了 |
| `scene_evaluation_warning` | 渲染成功,但版面复核没通过(有剩余问题) |
| `artifact_path`、`artifact_type` | 最终视频与类型 |

平台还写 `render_quality`(`low`/`medium`/`high`)、`render_max_retries`(10)、`scene_evaluation_max_retries`(5)、`last_render_result`(最后一次尝试,可能是失败的)、`code_fix_trace`(每次修复的记录)。**这些是平台运行记录,你可以不写**。如果想保留修复历史,写成 `code_fix_trace` 数组,每项记 `source`(`render`/`scene_evaluation`)、`outcome`、`applied`、`failure_reason`。

## 最小示例

渲染成功、没做版面复核:

```json
{
  "render_result": {
    "success": true,
    "final_generated_code": "from manim import *\n…",
    "scene_name": "MainScene",
    "output_target": "manim",
    "artifact_type": "mp4",
    "video_path": "final/MainScene.mp4",
    "artifact_path": "final/MainScene.mp4",
    "attempts": 1,
    "last_error": null,
    "tool_calls": 0,
    "execution_time_seconds": 38.2
  },
  "success": true,
  "render_success": true,
  "artifact_path": "final/MainScene.mp4",
  "artifact_type": "mp4"
}
```

渲染失败、没能修好:

```json
{
  "render_result": {
    "success": false,
    "final_generated_code": "from manim import *\n…",
    "scene_name": "MainScene",
    "output_target": "manim",
    "artifact_type": "mp4",
    "attempts": 4,
    "last_error": "NAME_RESOLUTION: NameError: name 'label_P' is not defined …",
    "tool_calls": 3,
    "execution_time_seconds": 6.1
  },
  "success": false,
  "render_success": false
}
```

## 保持一致

- `render_result.final_generated_code`、`scene.py`、`04-code-result.json` 的 `generated_code` **三者必须相同**。渲染阶段改过代码就同步回去。
- `video_path` 指向的文件必须存在。
- `scene_evaluation.approved` 为 `true` 时,`blocking_issue_count` 必须是 0。

## GeoGebra 的 RenderResult

目标是 GeoGebra 时,读 [../playbooks/05g-geogebra-verify-and-review.md](../playbooks/05g-geogebra-verify-and-review.md)。结构相同,取值不同:

```jsonc
{
  "render_result": {
    "success": true,
    "final_generated_code": "# GeoGebra command script\nSetCoordSystem(…)\n…",
    "scene_name": "GeoGebraFigure",
    "output_target": "geogebra",
    "artifact_type": "html",
    "artifact_path": "final/07_geogebra_preview.html",
    "attempts": 2,
    "last_error": null,
    "tool_calls": 1,
    "execution_time_seconds": 2.4
  },
  "scene_evaluation": { "evaluated": true, "approved": true, "…": "同 Manim,见上文" },
  "success": true,
  "render_success": true,
  "scene_evaluation_approved": true,
  "artifact_path": "final/07_geogebra_preview.html",
  "artifact_type": "html"
}
```

| 字段 | Manim | GeoGebra |
| --- | --- | --- |
| `output_target` | `manim` | **`geogebra`** |
| `artifact_type` | `mp4` | **`html`** |
| `scene_name` | `MainScene` | **`GeoGebraFigure`** |
| `video_path` | 视频路径 | **不写**(没有视频) |
| `artifact_path` | 视频路径 | **预览页路径**(`07_geogebra_preview.html`) |
| `success` | 渲染出了视频 | **每一条命令都重放成功** |
| `last_error` | 最后一次渲染的错误 | 最后一次失败命令的汇总,形如 `GeoGebra validation found 3 failing commands out of 10 after replaying the full script:` 加每条 `- Command 4 returned false: ...` |
| `geometry_path` | 几何报告 | 几何报告(`07_geogebra_geometry.json`) |

`scene_evaluation` 的字段**完全相同**。几点说明:

- `scene_name`、`sample_id`:GeoGebra 的采样是**场景指令**产生的,`sample_id` 就是 `# @scene` 的 `id`(`scene_1` 等);没有场景指令则是 `geogebra-initial`。`sample_role` 是 `scene_final` 或 `geogebra_construction`,`trigger` 是 `scene_visible` 或 `construction_complete`,`scene_method` 恒为 `construct`,`source_code` 和 `source_line` 是空。
- `OFFSCREEN` 的 `recommended_action`:平台对 GeoGebra 写 `expand_set_coord_system_range_first`(Manim 是 `expand_axes_coordinate_range_first`)。
- **`element_count` 和问题计数只覆盖有包围盒的元素**。GeoGebra 的文字和多边形没有包围盒,**不在这些数字里**(见 05g)。所以 `approved: true` 对 GeoGebra 的含义比 Manim 弱:**它不保证文字没有压线或越界**。
- 平台落库时会把预览页的路径换成存储路径,并把 `artifact_type` 记为 `html`、MIME 为 `text/html`。你本地写工作区里的相对路径即可。

**GeoGebra 额外值得保留的信息**(平台没有这些字段,它们来自 `mv_ggb_render.py`,放在你自己的备注里或回答里告诉用户,**不要塞进上面的标准字段**):`draggable`(真的能拖的对象)、`fixed_points`、`warnings`、`static`、`png_paths`。

## 保持一致(GeoGebra)

- `render_result.final_generated_code`、`figure.ggb`、`04-code-result.json` 的 `generated_code` **三者必须相同**。
- `artifact_path` 指向的预览页必须存在。
- `scene_evaluation.approved` 为 `true` 时,`blocking_issue_count` 必须是 0。
