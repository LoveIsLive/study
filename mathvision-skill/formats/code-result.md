# CodeResult(代码产物)格式

阶段 4 的产物。**字段名是 snake_case**(平台已统一)。阶段 5 的渲染读它的 `generated_code`。下面先讲 Manim;GeoGebra 见后面的一节。

## 完整示例

```jsonc
{
  "generated_code": "from manim import *\nimport numpy as np\n\nclass MainScene(Scene):\n    def construct(self):\n        …完整的可运行程序…",
  "header_code": "from manim import *\nimport numpy as np\n\nclass MainScene(Scene):\n    …骨架,末尾保留 # __SCENE_METHODS__ 占位行",
  "scene_entries": [
    {
      "scene_index": 0,
      "scene_id": "scene_1",
      "scene_method_name": "scene_1",
      "scene_code": "    def scene_1(self):\n        …",
      "validated": false
    }
  ],
  "scene_name": "MainScene",
  "description": "Per-scene Manim animation generated from approved storyboard",
  "output_target": "manim",
  "artifact_format": "python",
  "artifact_name": "MainScene",
  "target_concept": "",
  "target_description": "",
  "tool_calls": 3,
  "execution_time_seconds": 41.2
}
```

## 字段说明

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `generated_code` | **是** | **完整的、可直接运行的 Python 程序**。渲染只读这一个字段 |
| `header_code` | 否 | 静态骨架(含末尾的 `# __SCENE_METHODS__` 占位行)。逐场景生成时才有 |
| `scene_entries` | 否 | 每个场景的代码条目。逐场景生成时才有 |
| `scene_name` | 是 | 主场景类名,**固定为 `MainScene`** |
| `description` | 否 | 一句话描述这份代码是怎么来的 |
| `output_target` | 是 | `manim`(GeoGebra 见本文后面的一节) |
| `artifact_format` | 是 | `python` |
| `artifact_name` | 否 | 与 `scene_name` 一致,即 `MainScene` |
| `target_concept`、`target_description` | 否 | 历史字段,可以是空字符串 |
| `tool_calls` | 否 | 这份代码用了多少次模型调用。你没有这个概念,写你实际的生成次数,或 0 |
| `execution_time_seconds` | 否 | 生成耗时。可以写 0 |

平台里 `output_target` 和 `artifact_format` 有默认值(`manim`、`python`),`target_concept` 和 `target_description` 默认是空字符串。

## `scene_entries[]`

| 字段 | 说明 |
| --- | --- |
| `scene_index` | 从 **0** 开始的场景序号 |
| `scene_id` | 对应分镜场景的 `scene_id` |
| `scene_method_name` | 场景方法名,`scene_1`、`scene_2`……(按序号,不用标题) |
| `scene_code` | 这个场景的代码。平台存的是**模型返回的原始方法体**(通常不含 `def` 行,未经缩进规范化),规范化发生在拼装 `generated_code` 的时候。你可以存原始方法体,也可以存规范化后带 `def` 的完整方法,**但要保证拼装规则对它仍然成立**(见下) |
| `validated` | 平台总是写 `false`。你也写 `false` |

**这一层字段本来就是 snake_case**(`scene_index` 等),历史上是整个落库格式里唯一的 snake_case 嵌套,现在和外层一致了。

### `generated_code` 怎么得到

平台里 `generated_code` 是这样拼出来的(逐场景生成时):

1. 取 `header_code`(骨架),它末尾有一行 `    # __SCENE_METHODS__`。
2. 把所有场景方法依次拼成一个文本块:每个场景是 `    def scene_N(self):` 加缩进 8 格的方法体,场景之间空一行。
3. 把占位行**替换**成这个文本块。

**不要用"把各场景代码直接追加到 `header_code` 后面"的做法**:这样占位行会原样留在代码里,场景方法落在类的外面,得到的程序是错的。要把占位行替换掉。

整体一次写完(不逐场景)时:不需要 `header_code` 和 `scene_entries`,只写 `generated_code` 即可。

### 场景方法体的规范化

平台在拼装 `generated_code` 时,对每个场景的 `scene_code` 做这些处理,你拼装时也应该做到(上面的"追加"错误做法正是漏了这一步):

- 如果返回的内容带了 `def scene_N(self):` 这一行,**去掉它**,只留方法体;
- 统一换行(`\r\n` 和 `\r` 都换成 `\n`),制表符换成 4 个空格;
- 去掉整体多余的缩进(取所有非空行里最小的缩进量去掉);
- 方法体为空时写 `pass`;
- 最后重新缩进 8 格,外面套上 `    def <方法名>(self):`。

方法名只保留字母、数字、下划线;如果清理后为空,用 `scene_method`。

## 平台会对 `generated_code` 做的规整

落盘或渲染前,平台会对代码做两处自动修改。你写的时候就要符合,不要依赖它们:

1. **主场景类名强制成 `MainScene`**:把第一个继承了某个 `...Scene` 的类改名为 `MainScene`。
2. **`GTTSService` 迁移成 `EdgeTTSService`**:旧代码里的 `GTTSService` 会被替换。**新代码不要写 `GTTSService`**。

## 写成文件

你的工作区里除了 `04-code-result.json`,**还要写一份 `scene.py`**:内容就是 `generated_code`。

- 渲染工具读的是文件,不是 JSON。
- 改代码时改 `scene.py`,再同步回 `04-code-result.json` 的 `generated_code`(以及 `scene_entries`)。**两者必须一致**,否则下次不知道哪份是对的。

## GeoGebra 的 CodeResult

目标是 GeoGebra 时,同一个结构,取值不同。读 [../playbooks/04g-geogebra-code-generation.md](../playbooks/04g-geogebra-code-generation.md)。

```jsonc
{
  "generated_code": "# GeoGebra command script\nSetCoordSystem(-7.1, 7.1, -4, 4)\n# Scene sequence: Scene 1: 三角形 | Scene 2: 动点\n\n# Scene 1: 三角形\nA = Point({-4, -1})\n…\n\n# AUTOGEN_SCENE_BUTTONS_BEGIN\n# @scene {\"id\":\"scene_1\",\"title\":\"三角形\",\"show\":[\"A\"],\"hide\":[]}\n# AUTOGEN_SCENE_BUTTONS_END",
  "header_code": "# GeoGebra command script\nSetCoordSystem(-7.1, 7.1, -4, 4)\n# Scene sequence: Scene 1: 三角形 | Scene 2: 动点",
  "scene_entries": [
    { "scene_index": 0, "scene_id": "scene_1", "scene_method_name": "Scene 1: 三角形",
      "scene_code": "# Scene 1: 三角形\nA = Point({-4, -1})\n…", "validated": false }
  ],
  "scene_name": "GeoGebraFigure",
  "description": "Per-scene GeoGebra construction generated from approved storyboard",
  "output_target": "geogebra",
  "artifact_format": "commands",
  "artifact_name": "GeoGebraFigure",
  "tool_calls": 3,
  "execution_time_seconds": 41.2
}
```

和 Manim 的区别:

| 字段 | Manim | GeoGebra |
| --- | --- | --- |
| `output_target` | `manim` | **`geogebra`** |
| `artifact_format` | `python` | **`commands`** |
| `scene_name`、`artifact_name` | `MainScene` | **`GeoGebraFigure`**(平台常量;测试里出现过 `MathVisionFigure` 只是测试数据,不要用) |
| `generated_code` | 完整的 Python 程序 | **命令脚本**,一行一条命令,末尾是场景指令块 |
| `header_code` | 骨架,末尾有 `# __SCENE_METHODS__` 占位 | 头部:`# GeoGebra command script`、`SetCoordSystem(...)`、`# Scene sequence: ...`。**没有占位行** |
| `scene_entries[].scene_method_name` | `scene_1`、`scene_2` | **`Scene 1: 标题`**(平台这样命名,它不是函数名,只是段标题) |
| `scene_entries[].scene_code` | 方法体 | 这个场景的命令块,以注释行 `# Scene N: 标题` 开头 |
| 落成文件 | `scene.py` | **`figure.ggb`**(纯文本命令脚本) |

**拼装规则(GeoGebra 更简单):**`generated_code` = `header_code`,再依次拼上各场景的 `scene_code`,段与段之间空一行;最后追加场景指令块(`# AUTOGEN_SCENE_BUTTONS_BEGIN` 到 `END`)。**不需要缩进规范化,也没有占位行要替换。**再次生成时,先剥掉旧的场景指令块再追加新的。

**平台会对 `generated_code` 做的规整(GeoGebra):**

1. 如果代码被写在 ``` 代码围栏里,取围栏里的内容。
2. 视图命令:平台会让脚本里有 `SetCoordSystem`。分镜有 `coordinate_bounds` 时,**用 `coordinate_bounds` 生成的那一行覆盖脚本里的**;没有就在最前面补默认的 `SetCoordSystem(-7, 7, -4, 4)`。
3. 追加场景指令块(你没写 `# @scene` 行时,平台根据分镜自动生成;你写了就用你的)。

没有旁白相关字段:GeoGebra 没有 `VoiceoverScene`、没有 `voiceover_text`。

## 最小示例:整体一次写完

```json
{
  "generated_code": "from manim import *\nimport numpy as np\n\nclass MainScene(Scene):\n    def construct(self):\n        self.play(Write(Text(\"你好\", font=\"Microsoft YaHei\")))\n        self.wait(1)\n",
  "scene_name": "MainScene",
  "description": "Manim animation generated from approved storyboard",
  "output_target": "manim",
  "artifact_format": "python",
  "artifact_name": "MainScene"
}
```

注意:这样写**没有骨架**,所以没有 `self.world_point`、`self.objects` 等辅助方法,坐标映射、对象身份存储要自己保证。平台的静态检查在检测到"生成的坐标骨架"(同时出现 `_mv_x_range`、`_mv_y_range`、`_mv_axes`)时,才会核对坐标比例契约;自己写的整体代码不会被这条规则检查,但分镜有 `coordinate_bounds` 时,评审仍然要求坐标走统一比例尺的坐标系。

## 常见错误

- `generated_code` 里仍留着 `# __SCENE_METHODS__` 占位行(没替换)。
- 用"追加到 header 后面"的方式拼装,导致占位行还在、方法被放在类外面。
- 场景方法缩进不对:`def scene_N` 缩进 4 格,方法体缩进 8 格。
- 场景方法名不是 `scene_N`,而是用了标题或 `scene_id` 拼出来的长名字(骨架的 `construct()` 调的是 `scene_N`,对不上就会 `AttributeError`)。
- `scene_name` 不是 `MainScene`。
- `scene.py` 和 `04-code-result.json` 里的代码不一致。
- 有旁白时仍然用 `Scene` 作基类,或没有旁白时用了 `VoiceoverScene`。
- 在 JSON 里用了驼峰字段名(`generatedCode`、`sceneName`……)。**现在落库是 snake_case**。
- (GeoGebra)`scene_name` 写成 `MainScene`,或者 `output_target` 没写 `geogebra`。
- (GeoGebra)`generated_code` 里仍包含 Python 代码或围栏标记。
