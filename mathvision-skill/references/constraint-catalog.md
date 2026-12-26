# 约束目录

> 由平台的 `StoryboardConstraintCatalog` 导出,与代码保持一致。平台的校验器按这份目录检查分镜里的每一条约束。

## 怎么读这份目录

每条约束长这样:

```json
{
  "id": "可选,这条约束的稳定 id",
  "domain": "attachment",
  "relation": "label_for",
  "refs": { "label": "labelP", "anchor": "P" },
  "parameters": { "side": "up_right", "offset": 0.25, "clearance": 0.08 },
  "strength": "hard",
  "reason": "labelP 跟着 P 走"
}
```

- **`domain`**:11 个域之一,见下。
- **`relation`**:该域里的关系名。**必须用目录里的名字。**
- **`refs`**:引用其他对象,键是**角色名**,值是对象 id(一个用字符串,多个用字符串数组)。
- **`parameters`**:非对象的参数,键是参数名,值是字符串、数字、布尔、数组。**不要在这里放对象 id。**
- **`strength`**:`hard`(数学或语义不变量)、`repair_hard`(清理时必须保持)、`soft`(偏好)。
- **`reason`**:一句话说明。

### 目录行的记法

每个关系下有这些字段:

| 字段 | 含义 |
| --- | --- |
| 必填 refs | 必须出现的 ref 角色。这里列出的是**规范形式**,总是用它。校验器还接受一些别名(比如 `start` 也可以写成 `from`),但不要依赖别名 |
| 可选 refs | 可以出现的 ref 角色 |
| 必填参数 | 必须出现的 parameters 键 |
| 可选参数 | 可以出现的 parameters 键 |
| 枚举 | 某些参数只能取固定的值 |
| 拥有者角色 | 这条约束属于哪个对象:**对象级约束要写在这些角色所指的对象上** |
| 坐标衍生 | 是,表示被拥有的对象**不应带场景 `placement`**,位置由源对象算出 |
| 运动敏感 | 是,表示源对象移动时,这个对象要跟着变 |

### 通用规则

1. 对象级约束的 refs 里**必须包含拥有者对象自己的 id**。
2. 对象级约束**写在拥有者对象上**。`point_at` 的 `{"point":"lLeft"}` 属于 `lLeft`,不属于线 `l`。`label_for` 的 `{"label":"labelA","anchor":"A"}` 属于 `labelA`,不属于点 `A`。
3. 不要发明角色名(不要用 `seg1`/`seg2`、`line1`/`line2`、`ray`/`support`、`markers`、`phase`)。
4. 目录里列出的角色名就是规范名,**总是用它**,不要换成别名。
5. 约束引用的所有对象 id 必须已经存在(在注册表里或在当前场景的新对象里)。
6. `lies_on` 只用于点**恰好**在支撑对象上;"在线的某一侧"用 `on_side_of`。
7. 一个约束的 `refs` 引用的对象,在被使用的场景里必须可见,或者在注册表里有定义。

> 目录里还有一个兜底关系 `other`(每个域下都有)。它允许任意常见的 ref 角色和一些描述性参数。**不要主动用它**,它只是容错用的。找不到合适的关系时,先想想能不能用现有的关系组合表达。


## 11 个域

| 域 | 用途 |
| --- | --- |
| `placement` | 直接指定位置。 |
| `construction` | 对象由其他对象通过几何构造得到。这类关系几乎都是**坐标衍生**的:被拥有的对象不带 `placement`。 |
| `constraint` | 点或对象之间的位置、平行、垂直、共线、同侧或异侧等关系。 |
| `marker` | 角、弧、直角这类标记所测量的几何。**角标记必须用这个域。** |
| `metric` | 长度、角度等度量的相等或显示。 |
| `motion` | 对象怎样运动,沿什么路径,在什么范围内。 |
| `attachment` | 标签、偏移、固定在屏幕上的叠加。**Manim 里的标签用 `label_for`。** |
| `layout` | 安全区、避让、间距、对齐。 |
| `visibility` | 什么时候可见,什么时候淡出。 |
| `style` | 样式与其他对象保持一致。 |
| `lifecycle` | 跨场景持续,或在某场景之后退出。 |

`domain` 的取值只能是:`placement`、`construction`、`constraint`、`marker`、`metric`、`motion`、`attachment`、`layout`、`visibility`、`style`、`lifecycle`。

## placement(位置)

直接指定位置。

### `point_at`

- **适用**:对象级和场景级
- **必填 refs**:point
- **必填参数**:coordinate
- **可选参数**:positioning, tolerance
- **枚举**:positioning: absolute|relative
- **拥有者角色**:point
- **坐标衍生**:否
- **运动敏感**:否

## construction(构造)

对象由其他对象通过几何构造得到。这类关系几乎都是**坐标衍生**的:被拥有的对象不带 `placement`。

### `connects_points`

- **适用**:对象级和场景级
- **必填 refs**:object, start, end
- **可选参数**:tolerance
- **拥有者角色**:object、connector、segment、line、ray
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `line_through_points`

- **适用**:对象级和场景级
- **必填 refs**:line, point_a, point_b
- **可选参数**:tolerance
- **拥有者角色**:line、object
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `ray_from_to`

- **适用**:对象级和场景级
- **必填 refs**:ray, start, through
- **拥有者角色**:ray、object
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `vector_from_to`

- **适用**:对象级和场景级
- **必填 refs**:vector, start, end
- **可选参数**:tolerance
- **拥有者角色**:vector、object、arrow、directed_segment
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `intersection_of`

- **适用**:对象级和场景级
- **必填 refs**:point, object_a, object_b
- **可选参数**:which, tolerance
- **拥有者角色**:point、intersection
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `reflection_across`

- **适用**:对象级和场景级
- **必填 refs**:image, source, mirror
- **可选参数**:tolerance
- **拥有者角色**:image
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `rotate_about`

- **适用**:对象级和场景级
- **必填 refs**:image, source, center
- **必填参数**:angle
- **可选参数**:direction, branch, tolerance
- **枚举**:direction: clockwise|counterclockwise
- **拥有者角色**:image
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `midpoint_of`

- **适用**:对象级和场景级
- **必填 refs**:point, endpoint_a, endpoint_b
- **拥有者角色**:point、midpoint
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `projection_onto`

- **适用**:对象级和场景级
- **必填 refs**:projection, source, support
- **可选参数**:tolerance
- **枚举**:projection_type: perpendicular|oblique
- **拥有者角色**:projection、point、image、foot
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `parallel_through`

- **适用**:对象级和场景级
- **必填 refs**:line, through_point, reference
- **可选参数**:tolerance
- **拥有者角色**:line、object
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `perpendicular_through`

- **适用**:对象级和场景级
- **必填 refs**:line, through_point, reference
- **可选参数**:tolerance
- **拥有者角色**:line、object
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `perpendicular_bisector`

- **适用**:对象级和场景级
- **必填 refs**:bisector, endpoint_a, endpoint_b
- **可选参数**:tolerance
- **拥有者角色**:bisector、line、object
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `circle_through`

- **适用**:对象级和场景级
- **必填 refs**:circle, points
- **可选 refs**:center
- **可选参数**:tolerance
- **拥有者角色**:circle、object
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `minimum_of`

- **适用**:对象级和场景级
- **必填 refs**:marker, support
- **可选参数**:objective, range, tolerance
- **拥有者角色**:marker、point
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

## constraint(约束)

点或对象之间的位置、平行、垂直、共线、同侧或异侧等关系。

### `lies_on`

- **适用**:对象级和场景级
- **必填 refs**:point, support
- **可选参数**:range, tolerance
- **拥有者角色**:point
- **坐标衍生**:否
- **运动敏感**:否

### `on_side_of`

- **适用**:对象级和场景级
- **必填 refs**:object, reference
- **必填参数**:side
- **可选参数**:positioning, tolerance
- **枚举**:positioning: absolute|relative
- **枚举**:side: above|below|left|right|positive|negative
- **拥有者角色**:object、point、objects
- **坐标衍生**:否
- **运动敏感**:否

### `parallel_to`

- **适用**:对象级和场景级
- **必填 refs**:object, reference
- **可选参数**:tolerance
- **拥有者角色**:object、line
- **坐标衍生**:否
- **运动敏感**:否

### `perpendicular_to`

- **适用**:对象级和场景级
- **必填 refs**:object, reference
- **可选参数**:tolerance
- **拥有者角色**:object、line
- **坐标衍生**:否
- **运动敏感**:否

### `same_side_of`

- **适用**:对象级和场景级
- **必填 refs**:objects, reference
- **可选参数**:side, tolerance
- **拥有者角色**:objects
- **坐标衍生**:否
- **运动敏感**:否

### `opposite_side_of`

- **适用**:对象级和场景级
- **必填 refs**:objects, reference
- **可选参数**:side, tolerance
- **拥有者角色**:objects
- **坐标衍生**:否
- **运动敏感**:否

### `collinear`

- **适用**:对象级和场景级
- **必填 refs**:points
- **可选参数**:tolerance
- **拥有者角色**:points
- **坐标衍生**:否
- **运动敏感**:否

## marker(标记)

角、弧、直角这类标记所测量的几何。**角标记必须用这个域。**

### `angle_between`

- **适用**:对象级和场景级
- **必填 refs**:marker, vertex, line_a, line_b
- **可选 refs**:reference_line, normal
- **必填参数**:sector
- **可选参数**:direction, side_of_reference, tolerance
- **枚举**:sector: smaller|interior|exterior|reflex|directed|right
- **枚举**:direction: clockwise|counterclockwise|undirected
- **拥有者角色**:marker
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `arc_sweep`

- **适用**:对象级和场景级
- **必填 refs**:marker, center, start_boundary, end_boundary
- **必填参数**:direction, sector
- **可选参数**:radius, side_of_reference, tolerance
- **枚举**:direction: clockwise|counterclockwise
- **枚举**:sector: minor|major|directed|interior|exterior
- **拥有者角色**:marker、arc
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `right_angle_at`

- **适用**:对象级和场景级
- **必填 refs**:marker, vertex, start_boundary, end_boundary
- **必填参数**:side_of_reference
- **可选参数**:tolerance
- **拥有者角色**:marker
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

## metric(度量)

长度、角度等度量的相等或显示。

### `equal_length`

- **适用**:对象级和场景级
- **必填 refs**:members
- **可选 refs**:reference
- **可选参数**:tolerance
- **拥有者角色**:members
- **坐标衍生**:否
- **运动敏感**:否

### `equal_angle`

- **适用**:对象级和场景级
- **必填 refs**:members
- **可选 refs**:reference
- **可选参数**:tolerance
- **拥有者角色**:members
- **坐标衍生**:否
- **运动敏感**:否

### `equal_measure_group`

- **适用**:对象级和场景级
- **必填 refs**:members
- **可选 refs**:reference
- **可选参数**:measure, group, tolerance
- **枚举**:measure: angle|length|distance_to_line|radius|area
- **拥有者角色**:members
- **坐标衍生**:否
- **运动敏感**:否

### `distance_between`

- **适用**:对象级和场景级
- **必填 refs**:measurement, start, end
- **可选参数**:display, tolerance
- **拥有者角色**:measurement、label、object
- **坐标衍生**:否
- **运动敏感**:否

## motion(运动)

对象怎样运动,沿什么路径,在什么范围内。

### `moves_on_object`

- **适用**:对象级和场景级
- **必填 refs**:point, support
- **可选参数**:range, speed, loop, tolerance
- **拥有者角色**:point
- **坐标衍生**:否
- **运动敏感**:是

### `moves_along_range`

- **适用**:对象级和场景级
- **必填 refs**:object
- **必填参数**:range
- **可选参数**:positioning, speed, loop
- **枚举**:positioning: absolute|relative
- **拥有者角色**:object、point
- **坐标衍生**:否
- **运动敏感**:是

### `slider_driven`

- **适用**:对象级和场景级
- **必填 refs**:object
- **可选 refs**:slider
- **必填参数**:range
- **可选参数**:parameter, speed, loop
- **拥有者角色**:object、target
- **坐标衍生**:否
- **运动敏感**:是

### `follows_path`

- **适用**:对象级和场景级
- **必填 refs**:object, path
- **可选参数**:range, speed, loop
- **拥有者角色**:object、point
- **坐标衍生**:否
- **运动敏感**:是

### `trace_of`

- **适用**:对象级和场景级
- **必填 refs**:trace, source
- **可选 refs**:driver, support
- **可选参数**:range, sample_count, style, tolerance
- **拥有者角色**:trace、object、path、locus
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

## attachment(附着)

标签、偏移、固定在屏幕上的叠加。**Manim 里的标签用 `label_for`。**

### `label_for`

- **适用**:对象级和场景级
- **必填 refs**:label, anchor
- **可选参数**:offset, positioning, side, clearance
- **枚举**:positioning: absolute|relative
- **拥有者角色**:label
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `fixed_offset_from`

- **适用**:对象级和场景级
- **必填 refs**:object, anchor
- **必填参数**:offset
- **可选参数**:positioning, side, clearance
- **枚举**:positioning: absolute|relative
- **拥有者角色**:object、label、attached
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `anchored_to`

- **适用**:对象级和场景级
- **必填 refs**:object, anchor
- **可选参数**:offset, positioning, side
- **枚举**:positioning: absolute|relative
- **拥有者角色**:object、attached
- **坐标衍生**:是,被拥有的对象不带 placement
- **运动敏感**:是

### `fixed_overlay`

- **适用**:对象级和场景级
- **必填 refs**:object
- **可选参数**:position, anchor, margin
- **拥有者角色**:object、objects
- **坐标衍生**:否
- **运动敏感**:是

## layout(布局)

安全区、避让、间距、对齐。

### `keep_inside_safe_area`

- **适用**:对象级和场景级
- **必填 refs**:object
- **可选参数**:margin, positioning
- **枚举**:positioning: absolute|relative
- **拥有者角色**:object、objects
- **坐标衍生**:否
- **运动敏感**:否

### `avoid_overlap`

- **适用**:仅场景级
- **必填 refs**:objects
- **可选参数**:padding, priority
- **拥有者角色**:objects
- **坐标衍生**:否
- **运动敏感**:否

### `maintain_clearance`

- **适用**:对象级和场景级
- **必填 refs**:object
- **可选 refs**:from, reference
- **必填参数**:clearance
- **可选参数**:positioning, priority
- **枚举**:positioning: absolute|relative
- **拥有者角色**:object、objects
- **坐标衍生**:否
- **运动敏感**:否

### `group_alignment`

- **适用**:仅场景级
- **必填 refs**:objects
- **必填参数**:alignment
- **可选参数**:axis, spacing
- **拥有者角色**:objects
- **坐标衍生**:否
- **运动敏感**:否

## visibility(可见性)

什么时候可见,什么时候淡出。

### `visible_during`

- **适用**:对象级和场景级
- **必填 refs**:object
- **必填参数**:scenes
- **可选参数**:opacity
- **拥有者角色**:object、objects
- **坐标衍生**:否
- **运动敏感**:否

### `hidden_after`

- **适用**:对象级和场景级
- **必填 refs**:object
- **必填参数**:scene
- **拥有者角色**:object、objects
- **坐标衍生**:否
- **运动敏感**:否

### `fade_with`

- **适用**:对象级和场景级
- **必填 refs**:object, anchor
- **拥有者角色**:object、objects
- **坐标衍生**:否
- **运动敏感**:否

## style(样式)

样式与其他对象保持一致。

### `style_matches`

- **适用**:对象级和场景级
- **必填 refs**:object, reference
- **可选参数**:property, tolerance
- **拥有者角色**:object、objects
- **坐标衍生**:否
- **运动敏感**:否

## lifecycle(生命周期)

跨场景持续,或在某场景之后退出。

### `persistent_across_scenes`

- **适用**:对象级和场景级
- **必填 refs**:object
- **必填参数**:scenes
- **拥有者角色**:object、objects
- **坐标衍生**:否
- **运动敏感**:否

### `exits_after_scene`

- **适用**:对象级和场景级
- **必填 refs**:object
- **必填参数**:scene
- **拥有者角色**:object、objects
- **坐标衍生**:否
- **运动敏感**:否

## 常用写法示例

### 点在线上并沿线移动

写在点 `P` 上:

```json
[
  {
    "domain": "constraint", "relation": "lies_on",
    "refs": {"point": "P", "support": "numberLine"},
    "strength": "hard", "reason": "P 必须在 numberLine 上"
  },
  {
    "domain": "motion", "relation": "moves_on_object",
    "refs": {"point": "P", "support": "numberLine"},
    "parameters": {"range": "visible_line"},
    "strength": "hard", "reason": "P 沿 numberLine 滑动"
  }
]
```

### Manim 里的伴随标签

标签是独立对象 `labelP`,约束写在 `labelP` 上,**不写 `placement`**:

```json
{
  "id": "labelP", "kind": "text", "content": "P",
  "constraints": [{
    "domain": "attachment", "relation": "label_for",
    "refs": {"label": "labelP", "anchor": "P"},
    "parameters": {"side": "up_right", "offset": 0.25, "clearance": 0.08},
    "strength": "hard", "reason": "labelP 跟着 P"
  }]
}
```

### 固定在屏幕上的公式卡

```json
{
  "domain": "attachment", "relation": "fixed_overlay",
  "refs": {"object": "formulaCard"},
  "parameters": {"position": "top_right"},
  "strength": "hard", "reason": "formulaCard 保持为屏幕叠加"
}
```

### 对称点

写在对称点 `Bp` 上,**`Bp` 不带 `placement`**:

```json
{
  "domain": "construction", "relation": "reflection_across",
  "refs": {"image": "Bp", "source": "B", "mirror": "l"},
  "strength": "hard", "reason": "Bp 是 B 关于 l 的对称点"
}
```

### 角标记

写在标记对象 `angP` 上。顶点和两条边界都要过顶点:

```json
{
  "domain": "marker", "relation": "angle_between",
  "refs": {"marker": "angP", "vertex": "P", "line_a": "PA", "line_b": "PB"},
  "parameters": {"sector": "smaller", "direction": "undirected"},
  "strength": "hard", "reason": "显示 PA 与 PB 之间的小角"
}
```

边界 `PA`、`PB` 过顶点 `P`,要由它们自己的 `connects_points` 之类的约束体现:

```json
{
  "domain": "construction", "relation": "connects_points",
  "refs": {"object": "PA", "start": "P", "end": "A"},
  "strength": "hard", "reason": "PA 连接 P 和 A"
}
```
