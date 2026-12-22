# OnePlaytest · 游戏 Agent 独立验收

首个适配器是 Project Eternal。制作人定义玩家目标，游戏暴露有限的输入和观察接口，测试仓保存步骤、预期和独立判分。游戏只收到动作，不收到预期。Agent 可提出反例和复现步骤，不能替代判分程序或自行宣布发行通过。

## Android 手机触控取证

Windows 雷电 9 实例 0，使用本机 Android SDK 的 ADB。游戏在前台时运行 `python phone_probe.py` 截图，确认机库起点和 640×360 横屏后再运行 `python phone_probe.py --route touch`。仅显式指定 `--launch` 才启动模拟器。安装需同时传 `--install APK路径 --sha256 新包摘要`，覆盖需追加 `--replace-sha256 旧包摘要`。详见 `--help`。

截图和游戏日志位于 `runs/phone-*/`，仅供人工复核；固定坐标回放不自动识别起始画面，也不判定通关。

## 第一章触发覆盖

`python triggers.py` 在隔离 PC 编辑器中发现当前场景的物理回调组件和明确接入的 Zephyr 距离交互。新增、缺失、重复或失效的点均阻断通过。新增点时在 `triggers.py` 的 `SITES` 登记独立脚点与预期效果，补齐正向路线及反例。只有外侧探测点跟随碰撞盒计算。

查看 `runs/triggers-*/coverage.json`，用 route 和从零开始的 steps 查对应子目录的 `events.jsonl`。整章允许移动捷径但禁止注入进度；边界与回归用例允许检查点。覆盖率不代表每一条路径、每一帧或真机均通过。

反馈先用同一输入复现，修复后重放，对照 `runs/handling-*/metrics.json`。运行 `python handling.py` 验证多方位单按、Echo 助跑和侧面入座、转弯及反打、离开车道、侧倾与轮胎贴地。横墙 `barrier` 的 z 是相对起点的有符号距离（米），正负分别测试前进和倒车，0 拆除。

用 `sample` 逐帧取样；`corridor` 的 x 是通道宽与控制体宽度之比（西风车把 0.98 米，步行用胶囊直径；0 拆除），z 是长度。既要通过 1.25 倍窄道，也要在 0.35 倍重叠对照中检出穿透。胶囊和轮胎采样不能证明整车网格无穿模。编辑器日志出现 TMP 缺字同样判失败。

`python poses.py` 在隔离场景实测骑乘、步行、自动档和旧档。比较读档稳定后的玩家、西风与 Echo 位置、朝向和乘坐状态；另在深水保存、切换剧情进度再读档，验证溺水后继续回到入水前最后的安全点。海滩路线在两句对白之间保存，检查读回后已确认的字幕不重播、下一句仍能触发。

`python immersion.py` 检查短时没入、出水回氧、耗尽后的继续和读档、恢复移动。用 `realtime` 的 x 指定暂停期间的实时时长（最多 5 秒），不能用加速模拟帧代替。入水通过定点移位，不验证海岸寻路。

运行 `python ride_regression.py` 检查引导完成、停车实体、同侧下车、嵌墙退出、骑行到家和坡道。使用虚拟鼠标增量、骑乘移位和固定时间步长；不是设备帧率基准。

雷电 0 号实例中，步行靠近西风、Echo 跟随且出现交互提示后，运行 `python phone_probe.py --route ride`。逐张核对 USE 上车、DN 下车和再次上车；截图不自动判定通过。

### 手机分段复测

在同级目录布局 `Unity/Papers/OnePlaytest` 和 `Unity/ProjectEternal` 下运行 `python phone_stage.py`，用普通 Android 配置生成独立包 `runs/phone-stage/Android/Mobile/ProjectEternal.apk`。仅该包包含定位和观察脚本。安装时加 `--fixture training` 或 `--fixture ride`，切换起点时用同一参数加 `--restart`，在菜单里确认开始。后续每条命令都保留对应的 `--fixture`。

- 骑行：上车后用 `--step "stick 82 302 2100"` 在按住期间取证，松手后用 `--step "wait 2" --step capture` 复核。坐标基于 640×360，摇杆起点固定在 (82,282)。
- 登机：以触摸操作起飞、滑动瞄准并开火。结束后运行 `python phone_probe.py --fixture training --check-training`，要求日志中两靶初始满血、分别受损、最后清空。日志滚出缓存时证据不足，需复测。另看截图检查提示、遮挡和画面反馈。

## 重构前后怎么跑

Windows，Python 3.11+、.NET 10、Unity CLI、PE 指定版本的 Unity 和同机 PICO SDK。默认目录是 `Unity/Papers/OnePlaytest`，游戏位于 `Unity/ProjectEternal`。在本目录运行以下命令。首次导入资源较慢，不要手动打开隔离工程。

```powershell
python -m unittest discover
python accept.py --out runs/before.json
python play.py cases/smoke.json cases/chapter1.json
python play.py --chapter routes/first_chapter.json
python play.py --platform xr-sim cases/smoke.json cases/gaze.json
# 第一章 PC 触发覆盖（含整章、边界、Zephyr、chapter1 回归及两条首骑分支）
python triggers.py
# 改动后，同样重跑动态命令，再比较身份
python accept.py --baseline runs/before.json --out runs/after.json
```

- `accept.py` 检查静态约束和存档单测。原 GUID 消失要人工判断，路径迁移单独列出。输出不能覆盖，先选新文件名。它不能证明游戏可通关。
- `play.py` 每次读取已跟踪和未忽略的 PE 输入，在独立目录复制 Assets、Packages 和 ProjectSettings。不复制签名文件。使用独立公司名、产品名和 GUID，启动无界面 Unity Editor，测试前重置**测试产品**的 PlayerPrefs。使用同一个隔离缓存，串行执行，禁止并发。默认在 Windows 的 `C:/zzh/0Downloads/tmp/OnePlaytest-PE`，无 C:/zzh 时使用系统临时目录。更换源仓库或缓存异常时不要覆盖别人的工作区。
- `--reuse` 仅供开发者对已经启动的测试副本重放。不会同步当前工作树，不作为新版本的独立准出。不要把命令指向日常编辑器。
- 隔离副本从包清单排除会自动启动网络 Relay 的编辑器扩展 `com.unity.ai.assistant`，继续使用 `com.unity.pipeline` 和本地 Unity CLI。未修改 PE 的包和系统防火墙。
- `--chapter` 要求从新游戏经 13 次顺序推进进入第二章且相框已挂好，禁止存档、读档和设置进度。允许位置跳转，因此仍需无提示的步行、导航和节奏试玩。分段回归则可使用跳关、定位与存读档，见 [第一章路线](routes/README.md)。
- `runs/<UTC>-<id>/` 保存工作树 SHA、脏状态和输入指纹（manifest）、原用例、实际发给游戏的 plan、事件轨迹、Editor 日志、判分结果。对比时用相同用例与平台，保留首个失败步骤之前的输入。日志只在本地，可能有机器路径，不直接上传。

## 准出口径

| 检查层 | 能证明什么 | 不能推断什么 |
|---|---|---|
| 存档与资产 | ID、状态事件、场景表、资源身份是否变化 | 玩家能触发这些状态 |
| PC 编辑器 | 输入事件、物理接触、提示归属、相框状态和剧情顺序 | 打包后鼠标焦点、像素、声音或性能 |
| XR 模拟 | 独立副本为 Standalone 开启 XR 编译路径，加载 XR_Player，合成手柄、头显与注视数据 | PICO Android 虚拟按键、系统眼动、追踪精度或舒适度 |
| 设备验收 | 对应实际构建与设备的单独证据，见 [PICO](PICO.md) | 没跑的设备一律待测 |

现有 PC 和 XR 输入由同一套动作表达。参考 [Unity 输入事件](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.19/manual/Events.html) 和 [隔离输入测试](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.19/manual/Testing.html)。这里通过实际游戏场景消费虚拟设备事件，而不是把游戏状态赋值当作按键成功。纯逻辑和真实场景分开验收。

## Agent 复核

区分三种证据，不把预设路线当成新玩家体验：

- **盲玩**：测试员在外部设置检查点和起点，交接后只把当前画面可见文本和实际执行过的玩家动作传给 `blind.build_prompt`，在无仓库访问权限的新上下文中询问下一步。用 `blind.validate_action` 校验单步响应。不要提供本仓、路线、内部状态、坐标或判分记录。当前是离线接口，可见文本需人工核对，未实现实时看图与连续自主操作。
- **固定回归**：分段用例可以读档与跳阶段；连续路线允许定位和已知密码，不允许直接指定进度。批处理下若键盘文本未送达，驱动通过 TMP 的 ProcessEvent 输入字符，仍由游戏判断密码。不能据此判断密码可发现性、自然步行可达性或实体键盘输入。
- **事后复核**：只有复核者看内部证据。记录起点和所有辅助操作，卡住时先保留原轨迹，再从相同起点复现。给提示或重新定位后另计一次。

按 [用例协议](CASES.md) 提交受限动作。运行 `python review.py runs/<该次执行目录>` 从事件重新判分，输出可交给独立 Agent 的提示词与观测，不自动调用模型或上传。先复核建议，再把反例固化为用例。跨游戏移植时替换动作映射、采样器和业务断言，保留计划与回执分离、重放与独立判分。

## 原有接口

在本目录执行 dotnet run -c Release，直接编译 PE 工作树的 GameState.cs。锁定 14 个存档枚举、章节标识、回退、重复赋值与订阅生命周期。手动赋值只验证事件语义，无法证明玩家能到达目标。

在 ../OneProducer 执行 python studio.py 可强制检查本地两个开发分支的已提交快照，输出 runtime/pe-review.json。checks.py 核对 PC 场景顺序、XR 覆盖和检查点表。空列表表示未发现相应异常。分支更新会自动重查，未提交工作树不在快照中。

## 人工复核与待扩展场景

| 起点 | 操作 | 通过条件 | 反例 |
|---|---|---|---|
| 新档 | 调查控制台，到海滩找到 Echo | 目标逐步更新，Echo 只加入一次 | 往返触发区、重复按键 |
| ReturnHome / SacredActivated | 首次返家看终端，激活后再次返家才拿相框 | 楼层和提示归属正确，无复制或丢失 | 拿取前、拿取后分别重载 |
| ReturnToHangar | 从左右两侧接近并激活 Sacred | 脚保持地面，操作结束恢复控制 | 遮挡路线、连续激活、提前离开 |
| BoardSacred | 登舰进入第二章后重载 | 章节唯一推进、相框不残留在手上 | 中途取消、反复读档 |

先在隔离存档上用 [Unity InputTestFixture](https://github.com/Unity-Technologies/InputSystem/blob/develop/Packages/com.unity.inputsystem/Documentation~/set-up-test-fixtures.md) 重放按键和手柄，再用真实构建验证画面、音频及 XR 舒适性。观察者记录构建 SHA、输入、逐步目标、截图、异常和最后成功点。超时缩短输入，保存失败样本，修复前后重放。未实际运行时统一标为待试玩。
