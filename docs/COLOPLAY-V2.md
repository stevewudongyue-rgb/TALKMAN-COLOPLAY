# TALKMAN COLOPLAY II · 首个硬件适配候选

2026-12-01，依据已确认的 002 交互稿。硬件：480×480 圆形触屏、单点触摸、可旋转但不可按压的外圈。此目录只适配软件，不改变硬件。

## 范围与架构

- 独立 `cartridge-v2/`：`coloX-16C`、最低规格版本10，本地绘图，独立的触摸和转环状态机；固定安装名 `TalkManV2.rom`。
- 桌面基线为已审阅提交3221189（80／72），另建二代分支；一代工作目录中正在进行的81等未提交修改不进入本候选。
- 复用现有USB vendor接口3、OUT03／IN83；不占CDC、不推图片、不修改驱动、不重置设备。与官方程序是否可同时使用仍取决于端点所有权，不能宣称已解决共享读取。
- 沿用21号HELLO，扩展二代能力与每次连接的随机session；二代动作专用type22、状态type23，均携带`TM_TOUCH_2`与协议版本2。原19／20保留一代语义。
- 每次只允许一个待确认动作。动作序号只执行一次；有限重试、状态帧时效、桌面事务快照和回传ack防重复／过期。断线废弃会话与触摸，不重放离线动作。仅发送应用名和状态，不发送正文。
- USB首版使用电脑麦克风；二代设备录音与Wi-Fi暂不开放，避免把一代音频退出风险带进本次适配。不会加载麦克风模块。

## 交互

首页六个环形触区：工具、目标、指令、录音、AI改写、选区；中央填入。默认转环移光标；选区模式转环扩选。目标页转环浏览、点名称仅预览、中央确认后切换。录音点击开始／结束，取消独立。AI前后对照在电脑，转环滚动，屏幕确认／放弃。填入经现有桌面正文核对成功后显示5秒发送确认，第二次点击才发送，过期保留目标文字。

工具页提供退格、撤销、清空确认、收起／展开桌面、连接版本、退出。更新入口仅给手动安装说明，绝不下载一代ROM刷入二代。首版不提供“发送已有目标正文”快捷入口，发送只允许刚填入且经桌面核对的待确认事务。

触下反馈，原扇区松手执行；滑出即取消；换状态、转环或断线取消未释放触摸。只使用touch坐标，不依赖hotid；`inputcfg(1)`关闭触摸模拟按键；外围旋转暂按官方输入5／6，必须实机核对方向与脉冲映射。没有旋钮按压动作。

## 验证边界

Lua假宿主、协议、桌面事务与官方编译器可离线验证；这些不能替代二代成品的触摸坐标、字号、USB枚举、旋钮脉冲和长稳测试。一代关桌面后重启仍是独立未决问题，不能据此声称二代已修复。未获刷机授权，不代装或调用真实麦克风／模型／Agent。


## 安装与启动

1. 下载本分支 `cartridge-v2/dist/TalkManV2.rom`。保留固定文件名，通过官方 COLOPLAY Desktop 卡带管理手动导入，启动 **TALKMAN COLOPLAY II**。这只是应用卡带，不是整机固件。
2. 电脑运行二代测试入口：Windows 解压完整测试包，打开 `TalkMan.exe`；源码运行 `python talkman_v2_app.py`。不要仅复制 EXE，依赖位于同目录 `_internal`。
3. 设置 → COLOPLAY → USB 连接与二代指南，点击连接 USB。设备使用电脑临时握手身份，不需要填写 IP、重新编译配对卡带或安装驱动。
4. 顶部显示二代 USB 已连接后，先用空草稿验证转环、选区、目标预览及取消；然后再由用户主动验证麦克风和 Agent 填入。不要同时开启两个 TalkMan 客户端争用同一接口。
5. macOS 源码在 Apple Silicon Mac 运行 `bash TalkMan-构建二代Mac.command`，输出独立的 **TALKMAN COLOPLAY II Preview.app**。构建需要 Python、Xcode 命令行工具及 Homebrew Opus。GitHub PR 的 COLOPLAY II preview 工作流会生成 Windows 目录包和未签名、未公证的 Mac 测试 DMG；以实际 Actions 结果为准。

二代版本为 **0.2.0.2 / Preview 2，卡带 build 2**。桌面交互基于 TalkMan COLOPLAY 0.1.28.81 的填入后二次发送确认行为，设备端底座键返回是二代专属。配置目录独立为 `TalkMan-COLOPLAY-V2`，Mac 钥匙串服务与应用标识也独立；首次需要重新设置模型或使用内测服务，旧版配置不迁移、不覆盖。二代候选拒绝一代一键升级，后续二代包仍使用相同二代配置目录。

## 构建与离线复核

```powershell
# 整个官方编译器及 DLL 必须放在纯英文路径，-d 与输出路径也建议纯英文。
python cartridge-v2/build.py --tool C:/ColoDev/coloXtool_win32/coloXtool.exe --output C:/ColoDev/v2-build1
# 默认 Windows 构建仍为一代；必须传 -V2。
powershell -ExecutionPolicy Bypass -File ./TalkMan-构建Windows.ps1 -V2 -OutputDirectory dist-v2-preview -DependencyDirectory C:/TalkManDependencies
python -m unittest test_talkman_coloplay_v2 -q
python talkman_v2_app.py --self-check v2-check.json
```

编译器不随仓库分发。2026-12-01 复核官网 Windows 工具 SHA-256 为 `1bbc619b5a4a2987045ab82f81237970f420de6184b4cd6430d0b77e20b1e7a7`。工具自身目录含中文时曾返回 `ROM GEN FAIL, can't open`；完整工具移动到 ASCII 路径后编译成功。公开 ZIP 缺少调试运行库时还会报 `0xC0000135`，需要合法安装对应 Visual C++ 开发环境，不能用无关 DLL 替换或修改系统目录。

已构建 ROM 为 7065 字节，摘要见 `cartridge-v2/dist/metadata.json`；`hardware_verified=false`。源码、官方 ROM 编译、独立 Windows 目录包和 Mac 构建静态检查分别记录，不能混称实机通过。

离线结果：二代 Lua／USB 协议／实际 Tk 编辑事务 27 项；连同一代 USB、AI 对照回归合计113项通过。另一次桌面／焦点／更新组合98项运行中，3项按平台跳过、1项焦点断言失败；该项单独重跑通过，保留其桌面焦点敏感性说明。二代源码离线自检通过，未访问真实 USB、麦克风、模型或 Agent。

![实际 Lua 绘图代码的六状态离线预览](v2-preview/v2-contact-sheet.png)

截图由相同 Lua 绘图代码经 Pillow 假宿主生成；使用本机字体近似固件 16px 字体，不代表设备实拍。此前确认的设计稿在 `simulator-v2/index.html`，浏览器演示不控制真实设备。

## 实机验收待办

- 核对成品固件、`coloX-16C` 及 airdata 自定义消息能力；VID/PID和vendor接口是否沿用初代。
- 核对触摸原点、全屏坐标、5／6旋转脉冲方向、16px中文可读性和旋转跟手程度。
- 连续旋转／触摸移出／按住跨状态／拔线重连不得误填、误发送或复放旧指令。
- 目标页按名称仅预览，中央确认才切换；多于6个目标时转环换页，返回不切换。
- 底座 SYS 键按住 2999ms 不退出，持续到 3000ms 才返回卡带界面；短按后可以继续触摸。
- V1 的退出规则保持不变：长按左上实体键；不能把 V1 按键映射套到 V2。
- 一次录音、一次指令、一次改写对照、填入后5秒显式发送。退出模式及退出桌面分别观察设备稳定性。
- 与官方桌面客户端共存、空闲30分钟及退出后观察；未取得结果前不宣称一代重启问题已解决。

Windows 0.2.0.1 目录包曾通过 `--self-check`；Preview 2 的 Windows／Mac 安装包由 PR 工作流重新构建。当前未安装到用户系统；未调用真实麦克风或模型。
