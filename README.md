# OnePlaytest

游戏提供受信任的 Python 适配器，玩家只接收盲测观察。运行器负责按目标选择场景、统一判分和分目录保存证据，不维护游戏名、地图坐标、剧情触发器或操作序列。

```console
python goals.py --project <adapter-dir> --platform pc --list
python goals.py --project <adapter-dir> --platform pc --category vehicle
python goals.py --project <adapter-dir> --platform pc --goal restricted_parking
python goals.py --project <adapter-dir> --platform pc --goal towing --goal enclosed_view
python goals.py --project <adapter-dir> --platform pc --category vehicle --kind motorcycle --scene beach
```

- 仅加载受信任目录的 `playtest_adapter.py`。其 `catalog(platform)` 枚举 subject、category、kind、scene、goal 和 observe；未指定的条件不限。空集为 UNSUPPORTED（2），不启动游戏。
- 适配器提供 prepare(platform)、launch()、close()。每项 observe(out, record) 返回布尔观察值，缺项或非真值均失败（1）。结果见 runs 下的 results.json。测试会执行本地代码，勿使用不可信项目。
- 旅行要求进入载具、实际移动、抵达、离开载具；操控要求转向、静止稳定、通过窄道；接触要求阻止穿透且能脱困。恢复时检查视野和行动能力。具体数值和环境由游戏定义。
- 禁入区停车要求实际接近、全程未越界、停到允许位置、乘员离车、可再驶离、路过不误停。仅在边界撞停不算停车。由游戏定义边界、车位、接近路线和经过路线。
- 封闭视角检查有画面、保留外部回传、内部不受水面和室外直射光影响。回拖检查畅通时能拖、人员安全、排除阻挡可继续和松手停止。重复指定 `--goal` 可在同一会话执行多项目标。
- `blind.py` 隔离玩家可见信息和动作；`asset_gate.py` 提供 Unity 资源清点。运行 `python -m unittest discover` 验证框架。
