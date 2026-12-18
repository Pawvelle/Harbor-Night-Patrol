![Harbor Night Patrol — Vesper 在 04 号码头眺望海面](docs/promo/Harbor-Night-Patrol-EN-Wide.png)

# Harbor Night Patrol

《港区夜巡》是一款用 Unity 制作的单人第三人称射击游戏。你将扮演巡逻员 Vesper，从南海关进入 04 号码头，在货柜、巡逻车和装卸棚之间迎战四台 Kite-04 机械犬。击毁全部目标即可获胜，结算时可以查看用时和命中率。

[战斗演示](docs/QUAY_COMBAT_AB.mp4) · [移动演示](docs/QUAY_MOVEMENT.mp4) · [港区实景](docs/QUAY_ROUTE_SCENERY.jpg) · [方形宣传图](docs/promo/Harbor-Night-Patrol-EN-Square.png)

## 开始游戏

1. 克隆仓库，保留项目的完整目录结构。

   ```sh
   git clone https://github.com/Pawvelle/Harbor-Night-Patrol.git
   ```

2. 在 Unity Hub 中添加克隆得到的项目根目录，用 **Unity 6000.6.10f1** 打开，等待首次资源导入完成。
3. 在 Project 窗口打开 [Assets/Scenes/Main.unity](Assets/Scenes/Main.unity)，点击 **Play**。
4. 在 Game 窗口点击标题或按 **Enter** 开始。回合结束后再按 **Enter** 重新挑战。

## 键鼠操作

| 动作 | 按键 |
| --- | --- |
| 移动、转动视角 | WASD、移动鼠标 |
| 过肩瞄准 | 按住鼠标右键 |
| 射击 | 点击鼠标左键，按住持续射击 |
| 换弹 | R |
| 闪避、奔跑 | 点按 Shift 沿移动方向闪避，按住 Shift 向前跑 |
| 蹲伏、滑铲 | 按住 C 蹲伏，奔跑时按 C 滑铲 |
| 跳跃 | 空格 |
| 暂停、调整音量和鼠标灵敏度 | Esc |

**在掩体后开火时，先让枪口越过掩体边缘。** 子弹从枪口射出，即使准星已经对准目标，近处的货柜仍可能挡住子弹。每个弹匣装有 30 发子弹。换弹前可以先闪避到巡逻车后，或滑铲到矮墙后。

闪避次数上限为两次，每 3.2 秒恢复一次。机械犬靠近爆炸罐时，可以射击罐体引爆，记得给自己留出撤离的距离。

## 工程导览

| 想修改的内容 | 从这里开始 |
| --- | --- |
| 移动、镜头、弹道和回合流程 | [ThirdPersonGame.cs](Assets/Scripts/Harbor/ThirdPersonGame.cs) |
| 持枪姿势、瞄准和换弹动作 | [HarborFighter.cs](Assets/Scripts/Harbor/HarborFighter.cs) |
| 机械犬与寻路 | [HarborHound.cs](Assets/Scripts/Harbor/HarborHound.cs) · [HarborNavigation.cs](Assets/Scripts/Harbor/HarborNavigation.cs) |
| 标题、战斗界面和结算 | [HarborHud.cs](Assets/Scripts/Harbor/HarborHud.cs) |
| 主角与港区美术 | [Vesper](Assets/Characters/Vesper) · [港区资源](Assets/Env/Harbor) · [着色器](Assets/Shaders) |
| 主场景生成与光照烘焙 | [HarborStage.cs](Assets/Editor/HarborStage.cs) · [HarborDaylightBake.cs](Assets/Editor/HarborDaylightBake.cs) |

### 重建场景

正常游玩直接打开主场景即可。需要重新生成场景时，先提交或备份手动修改，以下命令会写回 `Main.unity`。

- **GirlShooter → Rebuild Harbor Art** 重新生成港区环境、材质、灯光与导航，沿用已有的动作控制器和机械犬预制体。
- **GirlShooter → Rebuild Harbor District** 完整重建场景，同时重新生成战斗资源。
- **GirlShooter → Bake Harbor Daylight** 只更新当前港区的日光和烘焙数据。

场景制作记录包括 [04 号码头的材质与建模](docs/PIER04_AFTERNOON.md)、[全港区光影与爆炸特效](docs/HARBOR_DISTRICT_RENDER.md) 和 [早期夜景美术方案](docs/ART_DIRECTION.md)。

<details>
<summary><strong>英文宣传图</strong></summary>

[横版原图](docs/promo/Harbor-Night-Patrol-EN-Wide.png) · [方形原图](docs/promo/Harbor-Night-Patrol-EN-Square.png)

<img src="docs/promo/Harbor-Night-Patrol-EN-Square.png" width="440" alt="Harbor Night Patrol 方形宣传图，Vesper 与港口吊机">

</details>

## 素材与署名

- **角色与动作**　Vesper 采用 VRoid Project 的千駄ヶ谷篠（Shino）骨架和部分贴图，原始署名及授权信息见 [Shino.vrm](Assets/Characters/Shino/Shino.vrm) 的元数据。走路、奔跑与待机动作来自 Unity Technologies Japan 的 [Unity-Chan](https://unity3d.jp/unity-chan/license?lang=en)（© UTJ/UCL）。早期版本的 Vita 模型来自 [VRoid Project](https://vroid.pixiv.help/hc/en-us/articles/360014900113)（[下载来源](https://opengameart.org/content/vroid-studio-cc0-models)）。
- **场景与战斗**　项目制作了港区布局、主街拱廊、渡轮工场、装卸棚、Kite-04 机械犬、HBR-30 系列武器及枪声。射击操作参考 [PUBG](https://support.pubg.com/hc/en-us/articles/360002074913-What-are-the-basic-game-commands)。
- **建筑、植被与车辆**　部分背景资产来自 Quaternius 的 [Downtown City MegaKit](https://quaternius.com/packs/downtowncitymegakit.html) 和 [Stylized Nature MegaKit](https://quaternius.itch.io/stylized-nature-megakit)，港务车基于 Innerscene 的 [Delivery Van](https://www.innerscene.com/tools/library/3d-parts/delivery-van-131990b3)。
- **材质与道具**　Poly Haven 提供 [Asphalt 02](https://polyhaven.com/a/asphalt_02)、[Concrete Pavement 02](https://polyhaven.com/a/concrete_pavement_02)、[Sandstone Brick Wall 01](https://polyhaven.com/a/sandstone_brick_wall_01)、[Old Sandstone 02](https://polyhaven.com/a/old_sandstone_02)、[Overhead Crane](https://polyhaven.com/a/overhead_crane) 和 [Hand Truck](https://polyhaven.com/a/hand_truck)。
- **字体**　EB Garamond、Barlow Condensed、Noto Serif SC 和 Noto Sans SC 的 SIL Open Font License 文件随 [界面资源](Assets/Env/Harbor/Operation) 提供。
