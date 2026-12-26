# Narrative(分镜)格式

阶段 3 的产物。字段名全部是 snake_case,与平台落库一致。阶段 4 的代码生成只读它。

## 结构总览

```
Narrative
├── target_description        字符串,整个动画的目标描述
└── storyboard
    ├── coordinate_bounds     整个分镜的世界坐标范围(含 padding)
    ├── continuity_plan       字符串,对象身份和布局怎样跨场景保持稳定
    ├── global_visual_rules   字符串数组,全局的视觉规则(含颜色与概念的对应)
    ├── object_registry[]     全局对象的规范定义(不含位置)
    └── scenes[]              场景,每个场景里是对象的"补丁"
```

**一个重要的区别:逐场景设计时的中间形态,和落盘的完整形态不一样。** 见本文末"逐场景设计时的中间形态"。落盘的 `Narrative` 只有上面这一种。

## 完整示例

下面是一个两场景的完整分镜,故意写得很小,用来展示结构。

```jsonc
{
  "target_description": "通过一个动点在数轴上的移动,展示函数的最小值及其位置",
  "storyboard": {
    "coordinate_bounds": {
      "x": { "min": -4, "max": 4 },
      "y": { "min": -1, "max": 3 },
      "padding": 1
    },
    "continuity_plan": "对象通过 object_registry 中的稳定 id 在场景间保持。附着对象跟随其锚点。",
    "global_visual_rules": [
      "解出的位置必须严格落在 coordinate_bounds 内。",
      "优先使用变换和持续的锚点,而不是重画。",
      "颜色含义:#38BDF8 表示数轴,#FACC15 表示最小值相关的强调。"
    ],

    "object_registry": [
      {
        "id": "numberLine",
        "kind": "line",
        "content": "从 -2 到 6、带整数刻度的数轴"
      },
      {
        "id": "P",
        "kind": "point",
        "content": "数轴上的动点",
        "constraints": [
          {
            "domain": "constraint", "relation": "lies_on",
            "refs": { "point": "P", "support": "numberLine" },
            "strength": "hard", "reason": "P 必须在 numberLine 上"
          },
          {
            "domain": "motion", "relation": "moves_on_object",
            "refs": { "point": "P", "support": "numberLine" },
            "parameters": { "range": "visible_line" },
            "strength": "hard", "reason": "P 沿 numberLine 滑动"
          }
        ]
      },
      {
        "id": "formulaCard",
        "kind": "equation",
        "content": "\\min = 2,\\ x \\in [1,3]",
        "constraints": [
          {
            "domain": "attachment", "relation": "fixed_overlay",
            "refs": { "object": "formulaCard" },
            "parameters": { "position": "top_right" },
            "strength": "hard", "reason": "formulaCard 保持为屏幕叠加"
          }
        ]
      },
      {
        "id": "minMarker",
        "kind": "point",
        "content": "最小值点标记",
        "constraints": [
          {
            "domain": "constraint", "relation": "lies_on",
            "refs": { "point": "minMarker", "support": "numberLine" },
            "strength": "hard", "reason": "标记停留在数轴上"
          },
          {
            "domain": "construction", "relation": "minimum_of",
            "refs": { "marker": "minMarker", "support": "numberLine" },
            "parameters": { "objective": "显示的函数值" },
            "strength": "hard", "reason": "minMarker 标出最小值的位置"
          }
        ]
      }
    ],

    "scenes": [
      {
        "scene_id": "scene_1",
        "title": "建立问题",
        "goal": "确立已知条件和要求的量。",
        "narration": "我们先摆好图形,明确要求的目标量。",
        "duration_seconds": 8,
        "camera_anchor": "center",
        "camera_plan": "静态 2D 视角。",
        "layout_goal": "主图形居中,边缘留出放标签的空间。",
        "safe_area_plan": "所有解出的位置严格落在 coordinate_bounds 内并留有余量。",
        "screen_overlay_plan": "无需固定在屏幕上的叠加。",
        "step_refs": ["画出数轴和动点,标出要求最小的量"],
        "constraints": [],
        "entering_objects": [
          {
            "id": "numberLine",
            "placement": { "positioning": "absolute", "x": { "min": -3, "max": 3 }, "y": { "value": 0 } }
          },
          {
            "id": "P",
            "placement": { "positioning": "absolute", "x": { "value": 2 }, "y": { "value": 0 } }
          },
          {
            "id": "formulaCard",
            "placement": { "positioning": "absolute", "x": { "value": 0 }, "y": { "value": 2 } },
            "style": { "color": "#111827", "font_size": 30, "z_index": 2,
                       "fill_color": "#FFFFFF", "fill_opacity": 1, "padding": 0.2 }
          }
        ],
        "persistent_objects": [],
        "exiting_objects": [],
        "actions": [
          {
            "order": 1, "type": "create",
            "targets": ["numberLine", "P", "formulaCard"],
            "description": "画出数轴,放上动点,再显示结论卡片。"
          }
        ],
        "notes_for_codegen": [
          "后续场景复用 numberLine 和 P,不要重新创建。"
        ]
      },

      {
        "scene_id": "scene_2",
        "title": "揭示最小值",
        "goal": "展示最小值及其所在位置。",
        "narration": "最小值是 2,在 x 等于 1 时取到。",
        "duration_seconds": 10,
        "camera_anchor": "center",
        "camera_plan": "静态 2D 视角。",
        "layout_goal": "图形居中,突出最小值点。",
        "safe_area_plan": "所有解出的位置严格落在 coordinate_bounds 内并留有余量。",
        "screen_overlay_plan": "无需固定在屏幕上的叠加。",
        "step_refs": ["标出最小值点"],
        "constraints": [],
        "entering_objects": [
          {
            "id": "minMarker",
            "placement": { "positioning": "absolute", "x": { "value": 1 }, "y": { "value": 2 } },
            "style": { "highlight_color": "#FACC15", "stroke_width": 3 }
          }
        ],
        "persistent_objects": [
          { "id": "numberLine" },
          { "id": "P" },
          { "id": "formulaCard" }
        ],
        "exiting_objects": [],
        "actions": [
          { "order": 1, "type": "create", "targets": ["minMarker"], "description": "在最小值点放一个高亮标记。" },
          { "order": 2, "type": "highlight", "targets": ["minMarker"], "description": "让高亮脉动一下,吸引注意。" }
        ],
        "notes_for_codegen": []
      }
    ]
  }
}
```

注意这个例子里:

- `numberLine`、`P`、`formulaCard` 在场景 1 的 `entering_objects` 里带位置,在场景 2 的 `persistent_objects` 里只写 `id`(位置和样式没变)。
- `minMarker` 在场景 2 才出现,所以它在**场景 2 的** `entering_objects` 里带位置,注册表里一开始就定义了它(平台里是逐场景设计,它会在场景 2 设计时才加入注册表;落盘时都在 `object_registry` 里)。
- 补丁里没有 `kind`、`content`、`constraints`。
- 场景 1 的 `persistent_objects`、`exiting_objects` 是空数组。

## `coordinate_bounds`

```json
{
  "x": { "min": -4, "max": 4 },
  "y": { "min": -1, "max": 3 },
  "z": { "min": -2, "max": 2 },
  "padding": 1
}
```

- `x`、`y` 必填,每个都要有数值的 `min` 和 `max`。
- **`z` 只在 3D 题里有**。2D 题**不能**出现 `coordinate_bounds.z`。
- `padding` 默认 1。
- 这是**含 padding 之后**的最终范围:各场景极值的并集,再向外各加 `padding`。
- 所有解出来的位置必须**严格在内**,等于边界也算越界。
- 平台在落盘时会做规整:`min`、`max` 倒置会被交换,缺 `min` 或 `max` 之一时用另一个补上,数值取整到有限位小数,`padding` 缺失或非正时用 1。

## `object_registry[]`:对象定义

```json
{
  "id": "P",
  "kind": "point",
  "content": "数轴上的动点",
  "style": { "color": "#FACC15" },
  "constraints": [ ... ]
}
```

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `id` | 是 | 稳定的 ASCII 标识,全注册表唯一 |
| `kind` | 是 | 具体的渲染或构造原语 |
| `content` | 是 | 对象显示的内容或数学描述。可见文字见 playbook 的规则 |
| `style` | 否 | 见下 |
| `constraints` | 否 | 见约束目录 |

**注册表里的对象不带位置。** 平台落盘时会把注册表对象的 `placement` 清空。

平台还会做一件事:如果一条对象级约束写在了错误的对象上,而它的拥有者角色明确指向**另一个已知对象**,平台会把这条约束**搬到**拥有者对象上。这只是兜底。你写的时候就要写对,因为只有拥有者角色**恰好指向一个已知对象**时才搬得动,有歧义时它会留在原地,然后在检查中被报为问题。

### `kind` 的取值

具体的原语,不要用宽泛的类型:

`point`、`line`、`ray`、`segment`、`vector`、`circle`、`arc`、`angle_marker`、`right_angle_marker`、`polygon`、`polyline`、`axes`、`number_line`、`function_curve`、`parametric_curve`、`implicit_curve`、`conic`、`region`、`brace`、`tick_marker`、`distance_marker`、`text`、`equation`、`image`。

- 避免 `graph`、`helper` 这类宽泛类型。
- 公式和符号标签用 `equation`,普通文字用 `text`。
- **避免 `text_card` / `formula_card`**,除非卡片本身就是教学内容。

## 场景字段

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `scene_id` | 是 | 稳定且唯一的 ASCII id。落盘时平台会统一重编号为 `scene_1`、`scene_2`…… |
| `title` | 是 | 简短的场景标题 |
| `goal` | 是 | 场景结束时学习者应理解什么、或解题推进到哪里 |
| `narration` | 是 | 这个场景的叙述,句子要对齐可见的节拍 |
| `duration_seconds` | 否 | 整数,大约时长。缺失或不为正时平台默认 8 |
| `camera_anchor` | 否 | 镜头主要关注的区域或锚点对象。默认 `center` |
| `camera_plan` | 否 | 镜头怎么动。3D 题要写 |
| `layout_goal` | 是 | 画面构图与主要元素的相对位置,包括视觉焦点在哪、空白在哪 |
| `safe_area_plan` | 是 | 解出的位置怎样保持在 `coordinate_bounds` 内,相对标签怎样在锚点周围保持可读 |
| `screen_overlay_plan` | 否 | 哪些文字或公式固定在视口而不跟着主图形 |
| `step_refs` | 否 | 这个场景对应推理图里的哪个步骤,**取节点的 `step` 文本**(不是节点 id) |
| `constraints` | 否 | 场景级的结构化约束(与对象级约束同格式) |
| `entering_objects` | 是 | 本场景新进入的对象补丁 |
| `persistent_objects` | 是 | 持续可见的对象补丁 |
| `exiting_objects` | 是 | 离场的对象,只含 `id` |
| `actions` | 是 | 动作列表 |
| `notes_for_codegen` | 否 | 场景级硬性实现约束的字符串数组 |

缺失的字段,平台会补默认值:标题 `Scene N`、目标取标题、叙述取目标、时长 8、镜头锚点 `center`、镜头计划 `Static 2D view.`、布局目标 "保持布局稳定且不杂乱"、屏幕叠加计划 "无需单独叠加",以及一句通用的安全区计划。你自己写总比用默认值好,默认值只是不让产物残缺。

### 对象补丁(`entering_objects` / `persistent_objects`)

```json
{
  "id": "P",
  "placement": { "positioning": "absolute", "x": { "value": 2 }, "y": { "value": 0 } },
  "style": { "color": "#FACC15" }
}
```

只有 `id`、可选的 `placement`、可选的 `style`。**不要写 `kind`、`content`、`constraints`**,平台落盘时会把它们删掉(进入和持续补丁里这三项是被清除的)。

- `entering_objects`:本场景新进入的对象,以及曾经退场后重新进入的对象。
- `persistent_objects`:持续可见的对象。位置和样式没有变化时只写 `{"id": "..."}`。
- `exiting_objects`:只写 `{"id": "..."}`,平台会清掉退场补丁里的 `style` 和 `placement`。

### `placement`

```json
{
  "positioning": "absolute",
  "x": { "value": 2 },
  "y": { "min": 0, "max": 3 }
}
```

- `positioning`:`absolute`(世界坐标)或 `relative`(相对锚点对象的偏移)。**只能是这两个值。**
- `x` / `y` / `z` 每个轴可以有 `value`(精确值)、`min` 和 `max`(范围)。
- **2D 题不能写 `z`。**
- **坐标衍生的对象不带 `placement`**(见约束目录里标"坐标衍生"的关系)。

### `style`

一个带类型的对象,**不要自造键**。所有可用的键:

| 键 | 类型 | 说明 |
| --- | --- | --- |
| `color` | `#RRGGBB` | 主前景色。文字是文字色,点是点色,线是备用描边色 |
| `fill_color` | `#RRGGBB` | 填充色。图形是内部填充,卡片是背景框填充 |
| `stroke_color` | `#RRGGBB` | 描边色。线是线色,图形是边框 |
| `highlight_color` | `#RRGGBB` | 强调色 |
| `opacity` | 0 到 1 | 整体透明度 |
| `fill_opacity` | 0 到 1 | 填充透明度 |
| `stroke_opacity` | 0 到 1 | 描边透明度。**只含描边的几何用这个,不用 `opacity`** |
| `stroke_width` | 数字 | 线宽 |
| `line_style` | `solid` / `dashed` / `dotted` / `dash_dot` | 线型 |
| `font_size` | 数字 | 字号。Manim 里不要小于 18 |
| `font_family`、`font_weight`、`font_style` | 字符串 | 字体相关 |
| `radius` | 数字 | 点的半径、圆或弧的半径 |
| `marker_size` | 数字 | 角或刻度标记的大小 |
| `padding` | 数字 | 仅卡片 |
| `corner_radius` | 数字 | 仅卡片 |
| `z_index` | 数字 | 图层顺序 |
| `point_size`、`point_style`、`decoration` | 数字 | **仅 GeoGebra** |
| `label_visible` | 布尔 | **仅 GeoGebra**。Manim 里不要用 |

- 颜色必须是 6 位十六进制 `#RRGGBB`,不要命名颜色、8 位十六进制、RGB 字符串。
- 透明度单独写,不要嵌进颜色。
- Manim 里没有 `point_size`、`point_style`、`decoration`、`label_visible` 的意义,**目标是 Manim 时不要写它们**。**目标是 GeoGebra 时可以写**,它们对应 `SetPointSize`、`SetPointStyle`、`SetDecoration`、`ShowLabel`(见 [../playbooks/03g-geogebra-storyboard.md](../playbooks/03g-geogebra-storyboard.md))。

### `actions[]`

```json
{
  "order": 1,
  "type": "create",
  "targets": ["numberLine", "P"],
  "description": "画出数轴,放上动点。",
  "voiceover_text": "我们先摆好图形。",
  "expected_seconds": 4
}
```

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `order` | 是 | 整数,场景内执行顺序 |
| `type` | 是 | `create`、`write`、`transform`、`highlight`、`move`、`fade_out`、`camera`、`restyle` 之一 |
| `targets` | 否 | 主要受影响的对象 id,每个都必须在注册表里 |
| `description` | 是 | 精确的可见变化和意图,以及为什么学习者应该注意到它 |
| `voiceover_text` | 否 | **仅在用户选了旁白时写**。中文,只给关键动作写 |
| `expected_seconds` | 否 | **仅在用户选了旁白时写**。带旁白动作的预期时长 |

缺失时平台会补:`order` 小于等于 0 时按位置编号,`type` 为空时默认 `transform`,`description` 为空时填一句通用的话("推进讲解,做一次精确的视觉更新"),`targets` 缺失时为空数组,`voiceover_text` 为空白时去掉,`expected_seconds` 不为正时去掉。**不要依赖这些默认值**:`transform` 并不是你想要的"出现",自己写清楚。

## 逐场景设计时的中间形态

逐场景设计时,每个场景产出的**不是**落盘的 `scenes[]` 元素,而是一个**包装**:

```json
{
  "scene": { /* 一个场景,字段同上 */ },
  "new_objects": [ /* 本场景首次引入的对象的完整定义 */ ],
  "coordinate_bounds_update": {
    "x": { "min": -3, "max": 3 },
    "y": { "min": 0, "max": 2 },
    "reason": "numberLine、P 和 formulaCard 在加 padding 前的原始解出位置。"
  }
}
```

- `scene`:场景本身,字段同上。
- `new_objects`:本场景首次引入的对象的**注册表定义**。这些要追加进全局注册表。已经定义过的对象**不要**重复出现。
- `coordinate_bounds_update`:本场景用到的世界坐标极值,**不含 padding**。2D 题没有 `z`。`reason` 简要说明哪些位置要求了这个范围。

### 汇总成落盘形态

所有场景都设计完后,合并成最终的 `Narrative`:

1. `scenes`:按顺序收集每个场景的 `scene`,并把 `scene_id` 重编号为 `scene_1`、`scene_2`……(按场景顺序)。
2. `object_registry`:按引入顺序收集所有 `new_objects`。注册表对象的 `placement` 清空。
3. `coordinate_bounds`:对所有 `coordinate_bounds_update` 取并集(各轴取最小的 `min`、最大的 `max`),再向外各加 `padding`(默认 1)。
   - 完全没有任何更新时,默认 `x: [-7, 7]`、`y: [-4, 4]`。
4. `continuity_plan`:`"对象通过全局注册表里的稳定 id 在场景间保持。"`(或你自己写的更具体的描述)。
5. `global_visual_rules`:至少包含"解出的位置必须严格在 `coordinate_bounds` 内"和"持续对象复用稳定的锚点";用过的调色板可以写成一条颜色含义的规则。
6. `target_description`:整个动画的目标描述。
7. 每个场景的 `step_refs` 设为对应推理图节点的 `step` 文本。

## 常见错误

- 在 `entering_objects` / `persistent_objects` 里写了 `kind`、`content`、`constraints`。
- 在 `new_objects` 里重复定义了已有 id。
- 退场的对象没有放进 `exiting_objects`,而是悄悄不再出现。
- 第一个场景的 `persistent_objects` 非空。
- 衍生对象(交点、中点、对称点、垂足、附着标签)写了 `placement`。
- 约束用了目录里没有的角色名,或写在了错误的对象上(写在了源对象而不是拥有者对象上)。
- 在 `parameters` 里放了对象 id。
- 2D 题写了 `placement.z`、`coordinate_bounds.z` 或 `coordinate_bounds_update.z`。
- 解出的位置贴着或超出 `coordinate_bounds`。
- 颜色不是 `#RRGGBB`,或与背景对比度不够。
- 对象 id 含非 ASCII 字符,或用了 `segmentAB` 这样带类型的冗余名字。
- 角标记没有顶点和有序边界,或边界线不过顶点。
- Manim 里用 `style.label_visible` 代替显式的伴随标签对象。
- 场景数与推理图节点数不一致。
- 没选旁白却写了 `voiceover_text`。
