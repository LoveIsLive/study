# Manim 静态骨架

阶段 4 的**固定模板**。由你拼装,不要让模型自由发挥。它提供统一比例尺的坐标系、对象注册表和一组辅助方法。写场景方法时依赖这些辅助方法,所以必须原样使用。

> 下面的代码由平台的 `CodeGenerationNode.staticManimSkeleton` 实际生成并导出,不是手抄。示例用的世界坐标范围是 x 在 [-5, 5]、y 在 [-3, 3],padding 为 1;骨架里的数字(`[-6.0, 6.0, 2.0]` 等)来自这组输入。

## 怎么用

1. 取下面对应你情况的模板(2D / 3D / 带旁白)。
2. 把 `self._mv_x_range`、`self._mv_y_range`、`self._mv_z_range` 三行替换成你自己的数值(见下面"范围怎么算")。
3. 把 `construct()` 里的 `self.scene_1()`……换成你的场景方法列表,**按场景顺序**。
4. 把 `# __SCENE_METHODS__` 这一行替换成所有场景方法的定义(每个方法 `def scene_N(self):` 缩进 4 格,方法体缩进 8 格)。
5. 场景方法名固定是 `scene_1`、`scene_2`……(平台按场景序号生成,不使用标题或 `scene_id`)。

## 范围怎么算

`self._mv_x_range` 的三个数是 `[min, max, step]`。

- `min`、`max`:分镜的 `coordinate_bounds` **再各向外加一次 `padding`**。
- `step`(刻度):取 `span / 8` 向上取到这几个值之一:`0.25`、`0.5`、`1.0`,或更大时取 `ceil(span / 8)`。`span = max - min`。span 为 0 时取 1.0。
- `y` 同理。3D 时还有 `z`:`z` 范围若 min 和 max 都是 0,则保持 `[0, 0, 1]`,不再加 padding。
- 数值写成带小数点的形式(`-6.0`,不是 `-6`)。

例:分镜 `coordinate_bounds` 是 `x: [-5, 5]`、`y: [-3, 3]`、`padding: 1`,则骨架里是 `x_range = [-6.0, 6.0, 2.0]`、`y_range = [-4.0, 4.0, 1.0]`。(x 的 span 是 12,12/8 = 1.5,向上取整得 2.0;y 的 span 是 8,8/8 = 1.0。)

### 提示:骨架在 `coordinate_bounds` 的基础上又加了一次 padding

分镜的 `coordinate_bounds` 已经含一次 padding(各场景极值的并集再向外加 `padding`);骨架建坐标系时又加了一次。所以上面的计算要加两次。

影响:坐标系比内容实际占用的范围更大,内容在屏幕上会比理想情况小一点。例如原始极值 x ∈ [-3, 3]、y ∈ [-1, 2],分镜 `coordinate_bounds` 是 x ∈ [-4, 4]、y ∈ [-2, 3],骨架坐标系用的是 x ∈ [-5, 5]、y ∈ [-3, 4],单位比例尺约 0.93;只加一次则约 1.30。

位置仍在坐标系内、比例均匀、不会出屏幕,只是留白偏大。画面显得偏小时,可以考虑在分镜里放大构造本身,或者告诉用户。不要为此去改骨架**:平台的静态检查会核对骨架里的比例尺和辅助方法(见检查清单),改了会被判为违反"坐标比例契约"。

## 2D 模板

```python
from manim import *
import numpy as np

class MainScene(Scene):
    def construct(self):
        self.objects = {}
        self.setup_shared_scene()
        self.scene_1()
        self.scene_2()

    def setup_shared_scene(self):
        self.objects = getattr(self, "objects", {})
        self._mv_is_3d = False
        self._mv_x_range = [-6.0, 6.0, 2.0]
        self._mv_y_range = [-4.0, 4.0, 1.0]
        self._mv_z_range = None
        self._mv_frame_width = 10.5
        self._mv_frame_height = 6.5
        self._mv_frame_depth = 4.0
        self._mv_unit_scale = 1.0
        self._mv_x_length = self._mv_frame_width
        self._mv_y_length = self._mv_frame_height
        self._mv_z_length = self._mv_frame_depth
        self._mv_axes = None
        self.axes = None
        if self._mv_x_range is not None and self._mv_y_range is not None:
            x_span = max(abs(self._mv_x_range[1] - self._mv_x_range[0]), 1.0)
            y_span = max(abs(self._mv_y_range[1] - self._mv_y_range[0]), 1.0)
            scale_candidates = [self._mv_frame_width / x_span, self._mv_frame_height / y_span]
            z_span = 1.0
            if self._mv_is_3d:
                active_z_range = self._mv_z_range if self._mv_z_range is not None else [-1.0, 1.0, 1.0]
                z_span = max(abs(active_z_range[1] - active_z_range[0]), 1.0)
                if self._mv_z_range is not None:
                    scale_candidates.append(self._mv_frame_depth / z_span)
            self._mv_unit_scale = min(scale_candidates)
            self._mv_x_length = x_span * self._mv_unit_scale
            self._mv_y_length = y_span * self._mv_unit_scale
            if self._mv_is_3d:
                self._mv_z_length = z_span * self._mv_unit_scale
            if self._mv_is_3d:
                self.axes = ThreeDAxes(
                    x_range=self._mv_x_range,
                    y_range=self._mv_y_range,
                    z_range=self._mv_z_range if self._mv_z_range is not None else [-1.0, 1.0, 1.0],
                    x_length=self._mv_x_length,
                    y_length=self._mv_y_length,
                    z_length=self._mv_z_length,
                )
            else:
                self.axes = Axes(
                    x_range=self._mv_x_range,
                    y_range=self._mv_y_range,
                    x_length=self._mv_x_length,
                    y_length=self._mv_y_length,
                    tips=False,
                )
            self._mv_axes = self.axes

    def world_point(self, x, y=0.0, z=0.0):
        if self._mv_axes is None:
            return np.array([x, y, z], dtype=float)
        if self._mv_is_3d:
            return self._mv_axes.c2p(x, y, z)
        return self._mv_axes.c2p(x, y)

    def c2p(self, x, y=0.0, z=0.0):
        return self.world_point(x, y, z)

    def world_vector(self, dx, dy=0.0, dz=0.0):
        return self.world_point(dx, dy, dz) - self.world_point(0.0, 0.0, 0.0)

    def world_radius(self, radius):
        return abs(radius) * getattr(self, '_mv_unit_scale', 1.0)

    def world_circle(self, x, y, radius, **kwargs):
        circle = Circle(radius=self.world_radius(radius), **kwargs)
        circle.move_to(self.c2p(x, y))
        return circle

    def world_arc(self, x, y, radius, start_angle=0.0, angle=TAU, **kwargs):
        return Arc(radius=self.world_radius(radius), start_angle=start_angle,
                   angle=angle, arc_center=self.c2p(x, y), **kwargs)

    def register_object(self, object_id, mobject):
        self.objects[str(object_id)] = mobject
        return mobject

    def get_object(self, object_id):
        return self.objects[str(object_id)]

    def has_object(self, object_id):
        return str(object_id) in self.objects

    def remove_registered_object(self, object_id):
        mobject = self.objects.get(str(object_id))
        if mobject is not None:
            self.remove(mobject)
        return mobject

    # __SCENE_METHODS__
```

## 3D 模板与 2D 的区别

只有三处不同,其余完全一样:

1. 类声明是 `class MainScene(ThreeDScene):`。
2. `setup_shared_scene` 里 `self._mv_is_3d = True`,并给出 `self._mv_z_range`(例如 `[-3.0, 3.0, 1.0]`)。
3. `setup_shared_scene` 的 `else` 分支(非 3D 分支)里用的是 `ThreeDAxes(...)` 而不是 `Axes(...)`;它只在 `_mv_is_3d` 为假时才会走到,3D 题实际走上面的 `ThreeDAxes` 分支,带 `z_range` 和 `z_length`。

## 带旁白的模板与 2D 的区别

文件头多出导入和常量,`MainScene` 的基类是 `VoiceoverScene`,`construct()` 开头多一行语音服务设置:

```python
from manim import *
import numpy as np
from manim_voiceover import VoiceoverScene
from mathvision_edge_tts import EdgeTTSService

VOICEOVER_SPEED = 1.5

class MainScene(VoiceoverScene):
    def construct(self):
        self.set_speech_service(EdgeTTSService(voice="zh-CN-XiaoxiaoNeural", global_speed=VOICEOVER_SPEED))
        self.objects = {}
        self.setup_shared_scene()
        self.scene_1()
        # ……其余与 2D 模板相同
```

**3D 加旁白**:骨架在有旁白时用 `VoiceoverScene`,没有 `ThreeDScene`,可能过不了评审的 `three_d_scene_required`。可以尝试把基类写成 `class MainScene(VoiceoverScene, ThreeDScene):`。这个组合我验证过:类能定义,能被平台的 3D 检测识别,并且 `manim render` 能跑通 `construct()`(相机设置和 3D 对象都正常)。**没有验证的是语音合成这一步**(需要联网访问 Edge TTS),所以带旁白的 3D 视频最终能不能出来还没有端到端验证,见阶段 4 playbook。

## 辅助方法速查

| 方法 | 用途 |
| --- | --- |
| `self.world_point(x, y, z=0)` / `self.c2p(x, y, z=0)` | 世界坐标点 → 屏幕位置 |
| `self.world_vector(dx, dy, dz=0)` | 世界坐标位移 → 屏幕位移 |
| `self.world_radius(r)` | 世界半径或度量长度 → 屏幕长度 |
| `self.world_circle(x, y, r, **kwargs)` | 世界坐标的圆,`kwargs` 传给 `Circle` |
| `self.world_arc(x, y, r, start_angle=0.0, angle=TAU, **kwargs)` | 世界坐标的弧,`kwargs` 传给 `Arc` |
| `self.register_object(id, mobject)` | 以分镜 id 登记对象,返回该对象 |
| `self.get_object(id)` | 取已登记对象 |
| `self.has_object(id)` | 是否已登记 |
| `self.remove_registered_object(id)` | 从画面移除,**但不删除登记**(注意:它只是 `self.remove(...)`,登记仍保留,之后可重新加回) |
| `self.axes` / `self._mv_axes` | 共享坐标系(有范围时) |

### 注意

- **不要覆盖** `x_length`、`y_length`、`_mv_unit_scale`,也不要重写这些辅助方法。
- **不要在场景方法里**重新定义导入、`MainScene`、`construct()`、坐标轴或这些辅助方法。
- 坐标系对象 `self.axes` 默认**没有被加进画面**(只是用来换算坐标)。需要显示坐标轴时,只有分镜里明确声明了 `axes` 或 `number_line` 对象才画。
- 没有任何范围(分镜没有 `coordinate_bounds`)时,`world_point` 退化成直接返回 `[x, y, z]` 的 numpy 数组,比例尺是 1。
- `remove_registered_object` 只负责移出画面,不负责动画。要做退场动画,先 `self.play(FadeOut(self.get_object("id")))`。

## 写场景方法

每个场景方法的形式:

```python
    def scene_1(self):
        # 1) 第一次出现的对象:创建并登记
        A = self.register_object("A", Dot(self.world_point(0, 0), color="#FACC15"))
        l = self.register_object("l", Line(self.world_point(-3, 0), self.world_point(3, 0), color="#38BDF8"))
        # 2) 动画
        self.play(Create(l), FadeIn(A))
        self.wait(1.0)
        # 3) 场景结束时的转场
        self.play(FadeOut(Group(*self.mobjects)), run_time=0.5)
        self.wait(0.3)
```

`scene_2` 里要用 `A`、`l`:

```python
    def scene_2(self):
        A = self.get_object("A")      # 已创建过,取回,不要重新构造
        l = self.get_object("l")
        self.add(A, l)                # 如果 scene_1 末尾清场了,要把需要的对象加回来
        ...
```

**转场与持续对象的冲突**:上面 `scene_1` 末尾的清场会让**所有**对象离开画面,包括分镜里 `persistent_objects` 要持续的。分镜里有持续对象时,不要整体清场,只淡出该退场的对象。

要点:
- 方法体缩进是 8 个空格(方法本身缩进 4 个)。
- 只写方法体不写 `def` 时,你需要自己加上 `def scene_N(self):` 这一行并正确缩进。
- 方法体为空时写 `pass`。
