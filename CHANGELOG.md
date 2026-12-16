# 变更日志（CHANGELOG）

> 规则：**每次改动都往最上面追加一条**，不许改写历史条目。
> 格式：`日期｜类型｜一句话` + 细节。类型取：规则 / 引擎 / 策略 / 数据 / 评估 / 测试 / 文档 / 工具。
> 只要涉及规则，必须写清「依据」并链接到 `docs/RULES.md` 的编号。
> 记录基线：测试数量的变化要写前后两个数，便于回溯是哪一步引入的。

---

## 2026-12-17（工具）— 性能测试工具包打成独立压缩包

**改了什么**：新增 `tools/package_benchmark.py`，把测速工具连同它依赖的引擎、模型、数据、基线打成一个 zip：
`dist\GuanDan-Benchmark-v1.zip`（**83.6 MB、46 个文件**，含训练数据与模型；也可用 `--no-data --no-model` 出轻量版）。
包内自带 `README.md`、`requirements.txt`、`run_benchmark.bat`（纯 ASCII + CRLF）、`run_benchmark.sh`（纯 ASCII + LF），解压后 `python -m tools.benchmark …`
即可用——不依赖仓库其它目录。包里有 `tools/benchmark*.py`、五个委托实现模块（scaling/roofline/dataloading/
batch/train-profile）及采样器、`game_engine/`、`players/`、`training/`、`evaluation/head_to_head.py`、
`evaluation/benchmark_v1_baseline.json`、`docs/HARDWARE.md`、`models/bc_games_20261103_v3.pt`、`training/data/games_20261103_v3.npz`。
**为什么**：服务器到货时要在那台机器上直接跑同一套基准，单独拷过去最容易漏文件（尤其 `evaluation/head_to_head.py` 和模型）。
**双击即用**：`run_benchmark.bat` 检测到没有 `.venv` 时会自己用系统 Python 建 `.venv`、`pip install -r requirements.txt`（失败会清掉半成品并提示）；不带参数默认跑 `run --preset standard --compare auto`，带 `--preset quick` 这类选项时自动补上 `run` 子命令（第一版漏了这一步，`run_benchmark.bat --preset quick` 会报 `invalid choice: 'quick'`，已修）。
**Ubuntu 服务器**：包内另有 `run_benchmark.sh`（LF，`bash run_benchmark.sh` 同样自动建 `.venv`、装依赖，找不到 `python3` 会回退试 `python` 并校验版本 ≥3.10；缺 `python3-venv` 会给 apt 提示）；脚本里 `--preset quick` 这类首参也自动补 `run`。包内 README 新增第六节：**V100/P100 老卡要先装带 `sm_70` 的 torch**（本机实测 `torch 2.11.0+cu128` 的 arch 列表没有 `sm_70`；示例用 `--index-url https://download.pytorch.org/whl/cu126` 装旧版 torch，再 `torch.cuda.get_arch_list()` 确认含 `sm_70` 才能跑推理）。
**验证**：解压到干净目录实跑 `list`、`run --preset quick`、`run --preset custom --modules train`、
`scaling --configs 1 --games 4`、`compare` 全部通过；另在干净解压目录实测 `run_benchmark.bat --preset quick`（挂已有 venv）、
`run_benchmark.bat list`、以及空目录下 `run_benchmark.bat list` 自动建 venv + 装 numpy（真实 pip，走镜像；沙箱内 ensurepip 被拦，属环境限制）；
`run_benchmark.sh` 同样实测：`bash -n` 通过、挂 venv 跑 `--preset quick` 通过、空目录 `bash run_benchmark.sh list` 自动建 venv + 装 numpy 通过（Git Bash）。
新增 `tests/test_benchmark_package.py` 3 条（含 launcher 自举与参数补全断言、.sh 的 LF/ASCII 断言）；测试 472 → **475**。

---

## 2026-12-17（补）— 文档：扩展性测试档位对齐服务器的 56 核 / 112 线程

**改了什么**：`docs/HARDWARE.md` 第六节的上机验收命令从 `--configs 1,2,4,8,16,32,64` 改为
`1,2,4,7,14,28,56,112`（2×Xeon 8176 = 56C/112T，按 7 的倍数取档），并补了判据：
28→56 仍明显上升 → 常驻进程定在 56 左右、再试 112 看超线程是否白赚；28 前后就拐平 → 瓶颈不在核数；
效率（加速比÷进程数）掉到 50% 以下的那一档就是实际该开的进程数上限。
第四节加注「32 vCPU 租用机 / 56C 服务器」各自用哪套档位。
「112 线程」的表述改为「56 核 / 112 线程（自我对弈是单线程进程，先按 56 个进程算）」。

**为什么**：之前写 `...32,64` 是按 EPYC 96C 的租用场景推的，和实际那台 56 核服务器对不上；
档位取 7 的倍数正好对齐双路 28 核 ×2，不浪费也不越界。纯文档改动，未动代码与测试（472 通过不变）。

---

## 2026-12-17 — 工具：清理零散的测速脚本，统一从 tools.benchmark 进

**改了什么**：删掉被统一入口覆盖的 5 个文件——`tools/speed_test.py`、`tools/benchmark_throughput.py`、
`tools/gpu_probe.py`、根目录 `run_speed_test.bat`、`run_train_speed.bat`；`train_speed.py` 保留
（逐轮 数据/计算/显存 拆分别处没有），改由 `tools.benchmark train-profile` 委托调用。
`tools/benchmark.py` 的 `DELEGATES` 增加 `train-profile`，`list` 一并列出五个委托子命令。

**为什么**：E22 已把入口统一了，但旧脚本还躺在 `tools/` 和根目录里，文档里也还留着旧命令，
容易跑错口径；`gpu_probe.py` 已无任何引用。

**没删什么**：`scaling_test.py` / `roofline_probe.py` / `dataloading_test.py` / `batch_ablation.py` /
`train_speed.py` 是委托子命令背后的实现，`benchmark_suite.py` 是 `run` 五项模块的引擎，
`gpu_metrics.py` / `resource_sampler.py` / `_sampler.ps1` / `_gpu_engine.ps1` 是采样辅助，全部保留。

**文档**：`docs/USAGE.md` 第 8 节补 `train-profile` 与清理说明；`docs/HARDWARE.md`、`docs/RENT_PLAN.md`
的命令改成统一入口；`docs/EXPERIMENTS.md` E22 补「清理（2026-12-17）」；`docs/SESSION_2026-11-04.md` 表下加注；
README 测试数同步。

**测试**：新增 `tests/test_benchmark_cli.py::test_delegates_point_to_the_surviving_modules`
（5 个委托各指向存在的模块、`list` 全部列出）；测试 471 → **472**。

---

## 未发布（2026-11-06）— 引擎：合法出牌缓存

**改了什么**：`GameState.get_legal_moves()` 加一层「最近一次局面」缓存，
`play()` 的合法性校验不再重复枚举同一份候选。

**为什么**：一局耗时剖析显示合法出牌枚举占 **89.5%**（其中 26.2% 是 `play()` 内部的重复枚举），
启发式选牌只占 9.2%、落子 1.1%。

**实测**：A/B 交替跑（10 局 ×4 轮）465 → 336 ms/局，**1.38×**；
6 局 ×4 轮 378 → 283 ms/局，1.33×。测试 468 → **471**。
详见 [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) E23。

---

## v1.1（2026-11-05）— 第一个「朋友能直接玩」的版本

**为什么发 v1.1**：v0.1 的 exe 借 Edge 的应用模式开窗，在管理员权限的机器上会白屏；
之后把窗口、数据回收、界面都改了一轮，改动量已经不是「补丁」级别，因此单独发一个版本。

**相对 v0.1 的变化**
- **窗口**：改为进程内嵌 WebView2（`interface/window_host/GuandanWindow.exe` + 3 个运行时 DLL），
  不依赖外部浏览器、管理员权限也不白屏；关窗即退出；缺 WebView2 时提示并退回默认浏览器。
- **数据回收**：新增 `mail.json` + 「发送给作者」按钮（`POST /api/send`），一局打完把记录打成 zip
  直接发到作者邮箱；没配邮箱或发不出去就存到「下载」并显示路径。另有 `upload.json` 自动上传、
  「导出对局」手动导出两种模式，以及接收端 `tools/collect_server.py` / `start_collector.bat`。
- **结束流程**：打完弹全屏结束面板 → 主按钮「发送这一局给作者」→ 成功后显示感谢并自动开下一局；
  不想发可点「不想发，直接开下一局」。去掉了原来的「再来一局」按钮。
- **手牌**：同点数的牌叠放（露 34px），牌面改左上角点数/花色，「配」角标移到左下；被压住的牌可选中。
- **版本号**：控制台标题与窗口标题显示 `v1.1`，README 徽章同步。

**实测**
- 打包冒烟：`tools.exe_smoke` 真打一局（20–32 步、79–123 行记录）通过；窗口标题「掼蛋人机对战 v1.1」。
- 邮件：专用 QQ 邮箱真实投递成功两封（源码一次、打包 exe 一次）。
- 测试 465 → **468 passed**。

---

## 2026-11-05（00:23）— 界面：同点数手牌叠放 + 打完一局弹窗、发完自动下一局

**需求**：27 张手牌平铺太占地方、同学说看不清；顶栏的小按钮不显眼，打完一局应该主动问一句。

**改动**
- `interface/index.html`：手牌按点数排序后，相邻同点数的牌叠压 18px（只露左侧 34px 的点数+花色）；
  牌面改成左上角排点数/花色（像真牌），「配」角标从右上移到左下，避免被下一张盖住；
  选中/悬停的 `z-index` 提到最上层，被压住的牌点左边缘照样能选中。
- 结束面板改成大弹窗：去掉「再来一局」按钮，主按钮是「发送这一局给作者」；
  发送成功后显示「谢谢你！记录已发到作者邮箱（…），下一局马上开始…」，约 1.4 秒后自动开新局；
  不想发的人有一行小字「不想发，直接开下一局」。
- `interface/app.py`：`pick_port()` 补传 `home=base`（此前邮件配置只有从 exe 所在目录启动才找得到）。

**实测**
- 27 张手牌：叠放前占满整行（最后一组贴边），叠放后行宽 1164px、单行不折；点被压住的那张能选中。
- 弹窗：`againBtn` 已不存在（测试断言）；感谢文案出现后弹窗自动关闭、手牌回到 27 张；跳过链接同样能开新局；无 JS 报错。
- 测试 465 → **468 passed**（新增叠放与弹窗流程断言）。
- 打包冒烟：22 步 / 79–92 行记录 / 通过。

---

## 2026-11-04（23:30）— 工具/界面：一键把对局记录发到作者邮箱

**需求**：朋友不会配网络、不会改配置文件，最好「打完点一下，记录就到作者邮箱」。

**新增**
- `interface/mailer.py`：读 exe 旁 `mail.json`（`to/host/port/user/password/ssl/timeout`）；
  `build_package()` 在内存里把记录打成 zip（含 `info.json`、`说明.txt`、可选 `备注.txt`，附每份 sha256）；
  `send()` 用 `EmailMessage` + `smtplib.SMTP_SSL`（或 STARTTLS）登录发送；`device_id()` 生成稳定匿名设备号（`mail_state.json`）。
- 界面右上角新增**「发送给作者」**按钮 → `POST /api/send`：配了邮箱就直接发；没配/发不出去
  就把 zip 存到「下载」（`GUANDAN_EXPORT_DIR` 可覆盖）并把完整路径显示在状态栏，不影响继续打牌。
- `tools.package_exe` 新增 `--email`、`--smtp-host/--smtp-port/--smtp-user/--smtp-password/--smtp-no-ssl`：
  打包时写入 `mail.json`，朋友解压双击即可零配置发送；说明文本按「发邮件 / 自动上传 / 导出文件」
  三种模式分别解释。缺 SMTP 参数时提前退出，不会打出「点了发不出去」的包。
- 安全提示（README / USAGE / 打包输出都会说）：`mail.json` 里的密码随包分发、可被解出，
  必须用专用邮箱 + 授权码，不用个人主邮箱登录密码；泄露后吊销授权码即可。

**实测**
- 源码：点「发送给作者」（未配邮箱）→ 状态栏「没有配置收件邮箱，已打包存到：…\guandan_<设备号>_<时间>.zip」，zip 1,362 B，内含 `human_*.jsonl`。
- 打包版：写入指向 `127.0.0.1:1` 的假邮箱配置 → 返回 `sent:false`、`reason:"发送失败：[WinError 10061]…"`，
  zip 1,358 B 正常落盘（证明「发不出去也不丢数据」这条兜底在 exe 里有效）。
- 真实的「发送成功」需要有效 SMTP 授权码，仓库内无法离网验证——这一点如实写在这里。

**测试**：458 → **465 通过**（`465 passed in 35.05s`）：`tests/test_mailer.py` 6 条（配置校验、打包内容、
假 SMTP 验证邮件字段/附件、设备号稳定）、`/api/send` 离线兜底 1 条、打包说明与配置 3 条；
`test_index_page_is_served` 增加「发送给作者」断言。

---

## 2026-11-04（23:20）— 工具/界面/文档：把「发给别人怎么玩、记录怎么收回来」写清楚

**问题**：包发给朋友后，对局记录只落在对方 `replay/`，没有任何回收通道；`upload.json.example`
和 `collect_server` 虽然存在，但用户不知道要先开接收端、再打包、朋友该点哪个按钮。

**新增**
- 网页右上角「导出对局」按钮 → `GET /api/export` 直接下载最新 `human_*.jsonl`（附件下载；
  打一半也能导；没有记录时 404「还没有可导出的对局记录」）。
- 窗口版同一个按钮走 `POST /api/export`：把文件复制到系统「下载」文件夹
  （可用 `GUANDAN_EXPORT_DIR` 指定），状态栏显示完整保存路径；复制失败退回日志目录。
- `tools.package_exe` 支持 `--upload-url` / `--token`（token 默认 `guandan-local`，地址必须
  http/https）：带地址时发布包写入 `upload.json`，朋友解压双击即用、每局自动回传；
  不带参数只放 `upload.json.example`，包内说明教玩家点「导出对局」把文件发回来。
- 随包提供 `start_collector.bat`：双击即在仓库根目录起接收端（`collected\`、端口 8790、
  口令 `guandan-local`），窗口保持打开即可。
- 文档：README「快速开始 → 方式一」补两种打包模式与接收端命令；`docs/USAGE.md` 的
  「免安装 exe」「收集别人的对局记录」两节按实际流程重写。

**测试**：450 → **458 通过**（`458 passed in 34.94s`）；本次可明确归属的新增 6 条
（打包说明/上传配置 4 条、导出接口 2 条），其余为同期其他改动带进来的测试。

**诚实边界**
- 导出/回传都只处理「最近一局」，没有整包历史；无记录时 404。
- 窗口版保存位置依赖系统「下载」目录，取不到时退回 replay 目录，文档不承诺固定路径。
- 自动回传要求接收方先开 `start_collector.bat`，且朋友机器能访问到该地址；
  公网使用需自备 HTTPS 与 token。

---

## 2026-11-04（22:20）— 工具/界面：exe 改用内嵌 WebView2 窗口，彻底解决白窗

**问题**：前两版 exe 用「Edge 的 `--app` 应用模式」开窗口。在关闭 UAC / 以管理员权限启动的机器上，
Edge 拒绝在提权进程里渲染，用户看到一片灰色空窗，关掉后还会弹「Edge 未响应，是否用普通权限重启」。
先加过「降权重启（`runas /trustlevel:0x20000`）+ 等服务就绪再开窗」，仍然无效。

**做法**：不借外部浏览器，改成**进程内嵌 WebView2**。
- `interface/window_host/GuandanWindow.cs`：C# WinForms + WebView2 外壳，1280×900、标题「掼蛋人机对战」，
  关掉窗口即退出；初始化失败弹提示后退出，交回启动器兜底。
- `tools/build_window_host.py`：从 NuGet 取 `Microsoft.Web.WebView2` 1.0.4314.35，用系统 `csc.exe` 编译，
  产物 `GuandanWindow.exe` + 3 个 DLL 存进 `interface/window_host/`。
- `interface/window.py`：优先用外壳，其次 Edge 应用模式，最后默认浏览器；`open_window` 改为返回 `(进程, 方式)`。
- `interface/app.py`：等页面真的被请求过（`Handler.page_served`）才认为窗口成功；5 秒内退出且没请求过页面 → 自动退回浏览器。
- `tools/build_exe.py`：把外壳与 DLL 用 `--add-binary` 打进包；缺文件时构建直接报错。
- Windows 权限问题不再是问题：WebView2 是宿主进程内的控件，不理会浏览器的「管理员模式」限制。
  因此 `interface/app.py` **不再**在检测到管理员权限时用 `runas` 降权重启（两个辅助函数和测试保留，
  作为历史方案与备用手段）。

**实测（本机）**
- 源码方式：窗口标题「掼蛋人机对战」、6 个 `msedgewebview2` 子进程；用窗口调试端口连进去截图，
  页面标题「掼蛋 · 人机对战」、正文 9,846 字符、含手牌与牌桌，不是白页。
- 打包版：`GuandanAI.exe` 起窗成功、`replay/` 生成记录；关掉窗口后主进程 exit 0。
- exe 冒烟（`--no-browser`）：24 步、86 行 / 53.4 KB、排名 `[3,2,0,1]`、通过。
- 包体积：文件夹 21.4 MB、zip 9.3 MB（外壳与 DLL 约 +0.9 MB）。

**测试**：444 → **450 通过**（窗口 3 条：外壳四件套、优先外壳、Edge 兜底；打包 2 条：说明含 WebView2、构建包含外壳）。

---

## 2026-11-04（22:10）— 文档/工具：论文初稿 + 人类偏好标注页

**新增 `docs/paper/`**
- `draft.md`（585 行 / 9,230 汉字）：以「不完全信息合作博弈 + 软目标」为线索的论文初稿，含 Soft-DMC 设计、
  BC 天花板、硬 DMC 失效分析、N1–N5 负结果清单、38 条参考文献。
- `NUMBERS.md`（364 行）：每个数字 → 数值、口径、来源实验编号/JSON 文件、复现命令；含「口径冲突」10 行与「待补」6 条。
- 每个关键数字在正文里用 `[E01]`–`[E22]` 等标记来源；没有来源的一律写「待补」，不估算填充。

**口径裁决（写作中发现并已纠正）**
- BC v3 对启发式 **53.00% 是 200 局（100 对）**，此前 README 误写成 400 局 → 已改正。
- v2 的 48.50%（400 局）与 51.50%（200 局复测）在置信区间内一致，属抽样波动；
  `PAPER_OUTLINE` 的「分边 49.0/48.0」是**胜率百分比**，不是局数。

**新增人类偏好标注工具（RLHF 数据收集）**
- `tools/review_server.py`：按 seed 重放 `replay/human_*.jsonl`，自动识别级牌；
  A = 真人当时的动作，B = 同局面引擎生成的另一合法动作；标注写 `replay/preferences.jsonl`（同一步覆盖）。
- `interface/review.html`：深绿主题、A/B 并排、手牌与上一手、进度条、`A`/`B`/`S` 快捷键。
- 已用无头浏览器实测：页面正常、按 `A` 后服务端统计 `0/103 → 1/103`、无 JS 报错。

**测试**：427 → **444 通过**（新增标注工具 17 条）。

## 2026-11-04（21:58）— 工具：exe 在管理员权限下自动降权重启 + 开窗前等待服务就绪

**现象**：用户双击 exe 后窗口是空白的（标题只有 `127.0.0.1`），按 F5 无效；关掉后 Edge
弹「现有实例正在以提升的权限运行」。

**根因**：exe 继承了管理员令牌（UAC 关闭或从提权父进程启动），而 Edge 拒绝以管理员权限运行，
于是应用模式窗口拿不到页面。

**做法**：
1. `interface/app.py` 新增 `is_elevated()` / `drop_admin_command()` / `relaunch_without_admin()`：
   检测到管理员权限时，用 `runas /trustlevel:0x20000`（受限令牌，不需要密码）把程序以普通权限
   重新拉起并退出当前进程；`--relaunched` 防止无限重启。
2. 新增 `wait_until_ready()`：开窗口前先轮询 `/api/state` 直到 200（最多 8 秒），
   避免服务还没起来就导航导致白页。
3. 使用说明与启动横幅补上「第一次启动要等几秒」「空白按 F5」「窗口没弹出来就复制地址」。

**验证**：源码与打包版都能起窗口并成功加载页面（`netstat` 可见 Edge 到本地端口的连接）；
`tools.exe_smoke` 32 步、123 行日志、通过。**管理员权限这条分支在本机无法复现**（当前会话不是管理员），
只能靠 `runas` 的受限令牌机制保证，已如实记录。

**测试**：425 → **427 通过**（新增降权命令行 2 条）。

## 2026-11-04（21:35）— 工具：exe 自带窗口 + 对局记录自动回传

**背景**：双击 exe 会去调浏览器，用户机器上还遇到 Edge「现有实例以提升权限运行」的冲突弹窗；
另外想把别人机器上打的对局收回来做人类数据，但没有回传通道。

**做法**：
1. `interface/window.py`：找 Edge，用 `--app=<url> --user-data-dir=<独立目录>` 开一个无地址栏的应用窗口；
   找不到 Edge 就退回默认浏览器；窗口进程一闪而过（被现有 Edge 接管/权限冲突）时也自动退回浏览器。
2. `interface/uploader.py`：后台线程上传 `replay/human_*.jsonl`。配置 `upload.json`（url/token），
   按 sha256 去重、失败指数退避（20s→300s）、状态写 `upload_state.json`，重启后自动补传；
   补传时跳过只有一两行的空壳日志；上传失败绝不打断游戏。
3. `tools/collect_server.py`：接收端（纯标准库）。`POST /upload` 校验 token / 后缀 / base64 / 大小 / sha256，
   按 `<sha16>_<原名>` 落盘并追加 `index.jsonl`，重复上传返回 `duplicate`；`GET /api/stats` 看统计。
4. `interface/app.py` 加 `--browser`、`--no-upload`、`--home`；`web_server.create_server` 增加 `on_log_ready`
   回调（每局结束、以及打到一半换局时触发），由启动器接到上传队列。
5. 发布包说明更新（窗口行为、上传开关），包里多一个 `upload.json.example`。

**实测**：源码端到端（起收集端 → app.py → 真打一局）收到 89 行 / 54.3 KB，队列清空；
打包版 exe 同样验证通过（含“上次没传完”的补传：同一批 2 个文件都传上去了）。
窗口模式在沙箱里只能确认进程被拉起（Edge 在本机的提权会话里会立刻退出），
所以额外加了“窗口没起来就自动退回浏览器”的兜底，实际观感需要用户双击确认。

**测试**：404 → **423 通过**（新增 uploader 8 条、collect_server 7 条、window 3 条、web 回调 1 条）。

## 2026-11-04（21:20）— 文档：仓库转为公开项目，README 重写为正式门面

**背景**：仓库已公开（`github.com/gyk0627/Guandan-AI-Lab`），原 README 是内部工作文档（1023 行，
含「严禁」「不许虚报」「接手须知」等对内语气，且规则表里连对/飞机的旧口径已过期）。

**做法**：
1. `README.md` 整篇重写：徽章 + 定位与诚实边界 + 两张截图 + 特性 + 快速开始（下载 exe / 源码）+
   实测结果表（每项带条件）+ 目录结构 + 文档索引 + 路线图 + 已知局限 + 参与方式 + 引用 + 许可证。
2. 长的操作细节迁到新的 `docs/USAGE.md`（环境、测试、对局、界面、exe、数据管线、训练、评估、基准、排错）；
   原 README 第六～八、十一节的内容按当前命令与数字重写，不再复制过期示例。
3. 新增 `CONTRIBUTING.md`（规则依据 / 测试先行 / 数字可复现 / 不喂隐藏信息 / 不删历史 / Windows 脚本约定）。
4. 新增 `LICENSE`（MIT）。
5. 参考材料归档到 `docs/reference/`：论文原件、手写规则照片、负责人 8 阶段路线原文；
   `.gitignore` 补 `torchinductor_*/`。
6. 修正过期表述：编码器 198 维 → 258 维、参考模型 `bc_v7_5000_40ep.pt` → `bc_games_20261103_v3.pt`、
   测试 370 → 404、「私有仓库」→ 公开。

**验证**：所有相对链接指向的文件均存在；`pytest tests -q` 仍为 404 通过（本次仅改文档与忽略规则）。

---

## 2026-11-04（21:00）— 界面 / 工具：点「新的一局」不再留下空壳日志

**现象**：服务端启动时会先建一个默认会话，于是 `replay/` 里先落一个 `human_*.jsonl`；
用户一进来就点「新的一局」，这个文件只有 `game_start` / `game_end` 两行（约 200 字节），
打完的 exe 冒烟测试还因此偶尔读错文件（按文件名排序，同一秒内的两个会话字典序不等于时间序）。

**修法**：
1. `interface/web_server.py`：`GameSession` 加 `moves` 计数（每次 `_act` 加一）；
   `/api/new` 收尾旧局时，若 `moves == 0` 就把那个空日志删掉（收尾失败也不影响开新局）。
2. `tools/exe_smoke.py`：取「本局新文件」时按 `st_mtime` 取最新，不再依赖文件名字典序；
   行数不足的报错里带上文件名，方便定位。

**验证**：
- 新增 `tests/test_web.py::test_new_game_does_not_keep_an_empty_log`：只看状态不出牌 → 点新局 → 目录里仍只有 1 个日志文件，且是新的那个。
- 测试：**403 → 404**，全量 `404 passed in 30.22s`。
- exe 重新打包（`dist/GuandanAI-win64.zip`，8.9 MB），`tools.exe_smoke` 实测：27 步、记录 **98 行 / 56.3 KB**、`replay/` 只剩本局一个文件。

---

## 2026-11-04（20:50）— 工具：性能测试收成一个入口（预设 / 对比 / v2 报告）

> 目标（负责人）：把散在 `tools/` 下的测速脚本整合优化，
> 别再让人记十几个命令、也别再出现"同一个指标两个脚本差 5%"。

### 新增

1. `tools/benchmark.py`：唯一性能测试入口，用法统一成 `python -m tools.benchmark <子命令>`。
2. `run` 子命令：内置三档预设 `quick` / `standard` / `full`，外加 `custom`；
   `--games`、`--pipe-games`、`--train-epochs`、`--out`、`--warmup-seconds` 可覆盖预设参数。
3. `compare` 子命令：两份报告逐项对比，认 v1 / v2 两种格式；
   只比两边都有的数字，吞吐类 ≥1.10 判「更快」、≤0.90 判「变慢」，其余「持平」（延迟类方向相反）；
   `module_seconds` / `seconds` / `samples` / `games` / `decisions` 这类测量过程字段跳过。
4. `list` 子命令：列出预设、子命令与报告目录。
5. 统一报告：`evaluation/bench_<预设>_<时间>.json`，schema `gandan-benchmark/2`，
   顶层 `schema / kind / preset / created / duration_seconds / warmup / host / config / modules / resources`；
   所有预设共用同一套预热（0.3 秒以上，CUDA 上下文 / cublas 先热）。
6. 委托子命令 `scaling` / `roofline` / `dataloading` / `batch`：转调旧脚本，旧实现不搬家。
7. `tools/speed_test.py`、`tools/benchmark_throughput.py` 顶部加「[已合并]」提示，**行为保留**，旧命令仍可跑。
8. `tests/test_benchmark_cli.py`：覆盖预设工作量递增、报告拍平、指标方向判定、对比判定、
   v1/v2 报告兼容、`compare` 落盘、`list` 输出、`custom` 缺参数报错。

### 预设

| 预设 | 模块 | 对局数 | pipe 局数 | 训练轮数 | 推理每档 | 量级 |
|---|---|---:|---:|---:|---:|---|
| `quick` | cpu, inference | 20 | — | — | 0.4 秒 | 约 20 秒 |
| `standard` | 五项全跑 | 40 | 12 | 1 | 1.0 秒 | 约 3 分钟 |
| `full` | 五项全跑 | 100 | 30 | 2 | 2.0 秒 | 约 10 分钟 |

### 实测

- 2026-11-04 20:07 跑 `run --preset quick`（本机 RTX 5060 Laptop）：总耗时 **7.5 秒**；
  CPU 模拟 **5.72 局/秒**（554.5 决策/秒）；推理 batch 1/8/16/32/64/128 =
  2,607 / 20,906 / 44,515 / 85,504 / 166,121 / **337,120 次/秒**；
  状态编码 0.031 ms + 每候选 0.005 ms；CPU 均值 23.9%、显存峰值 1,451 MB、
  功耗均值 23.1 W、54℃、3D 引擎峰值 92%（均值 36%）。
- 对比 v1 基线（同机，2026-11-03 23:22）：CPU **1.21×**、batch 1 **1.37×**、batch 128 **1.15×**。
- 测试：**393 → 403**（新增 10 条），全量 **`403 passed in 26.02s`**，无 failed / skipped / xfailed。
- 文档：`README.md` 第七节重写为「一条命令跑基准 / 对比 / 旧脚本仍可用 / 硬件结论」；
  `docs/EXPERIMENTS.md` 新增 **E22 统一性能测试入口**。

### 诚实边界

- `quick` 只跑 CPU + 推理，**不覆盖训练 / 导出 / 端到端**；完整五项要跑 `standard` / `full`。
- `compare` 只比字段名完全相同的项，旧报告缺字段就跳过；"没报变慢"不等于"所有指标都没变"。
- `direction()` 现按 `LOWER_IS_BETTER` 正则判断方向，`inference.ms_per_batch`、`train.bc_seconds_per_epoch` 这类「单位夹在中间」的指标也能判对（修复前会被当成「仅参考」整行跳过）；对应测试已转正。
- 旧脚本的实现没有删除，只是加了「[已合并]」提示；`scaling` 等委托子命令的报告仍是旧格式，不套 v2 外壳。

---

## 2026-11-04（20:05）— 工具：人机对战打包成双击即玩的 exe（含图标、使用说明、发布 zip）

> 目标（负责人 m02790）：弄不到服务器、也没时间，先把「能做的」做好——
> 比如把网页人机对战做成 exe 包方便使用，把测速模块整合优化。

### 新增

1. `interface/app.py`：exe 启动器。从 8765 起**自动往后找空闲端口**（最多试 20 个）、
   自动开浏览器、把对局记录写到 exe 旁边的 `replay/`、关黑窗口即退出。
2. `tools/make_icon.py`：用 Pillow 现画图标（深绿圆角底 + 白牌 + 红桃），
   输出 `interface/guandan.ico`（16/32/48/64/128/256 六个尺寸 29 KB）和各尺寸 PNG 预览。
3. `tools/build_exe.py`：PyInstaller 封装。`--onefile`（单文件）/ `--onedir`（文件夹），
   排除 torch/numpy/pandas 等大包（打包版用启发式策略，纯 Python）。
4. `tools/package_exe.py`：一键出发布包——打包 → 写 `使用说明.txt`（UTF-8 BOM，记事本不乱码）
   → 压 `dist/GuandanAI-win64.zip`。
5. `tools/exe_smoke.py`：端到端冒烟测试。起 exe → 用「提示」第一手打完一整局 →
   校验排名 4 人、对局记录行数。**这是「真的能玩」的唯一证据**。
6. `build_exe.bat`（纯 ASCII + CRLF）+ `interface/__init__.py`（让 `interface` 成为正规包，PyInstaller 好找）。
7. `tests/test_exe_package.py` **7 条**：入口/网页存在、ico 文件头合法、大包被排除、
   源码运行时目录正确、端口回退跳过占用、20 个端口都占用时报可读错误、说明文件含「解压/双击」。

### 为什么交付「文件夹版」而不是「单文件版」

单文件 exe 启动时 PyInstaller 要把 VCRUNTIME140.dll 等解压到系统临时目录；
本机沙箱禁止这个写操作，报 `[PYI-...:ERROR] Failed to extract VCRUNTIME140.dll: failed to open target file!`。
**没法在本机验证的东西不交付**，所以发布包用 onedir 文件夹形态（也能双击、启动更快）；
想要单文件在普通桌面环境跑 `python -m tools.build_exe` 即可（本机也能构建出来，只是启动会踩沙箱）。

### 实测

- 构建：`python -m tools.package_exe` → 文件夹 20.2 MB、zip **8.9 MB**、耗时 4.2 秒。
- 从 zip 解压后的干净目录跑 `tools.exe_smoke`：起进程 → 界面 200 →
  一局 **25 步 / 出牌 8 次 / 过牌 17 次 / 排名 4 人** → 记录 `human_20261104_200437_776330.jsonl` **100 行 / 59.6 KB** → 通过。
- 图标：从 exe 抽出 32×32 图标核对，就是画的那张牌。
- 测试：**386 → 393**，全量 `393 passed in 26.04s`。

### 诚实边界

打包版 AI 是**启发式**（不记牌、不猜牌），和神经网络版在实验室打成 53:47，同一档次；
神经网络要 PyTorch（2 GB+），不进 exe。`dist/` 已加进 `.gitignore`（构建产物不入库）。



> 现象（负责人截图）：双击 `interface/start_gui.bat` 后窗口里全是
> `'?echo' 不是内部或外部命令`、`'C:\...\interface\.."' 不是内部或外部命令`、`系统找不到指定的路径`。

### 根因

这个文件是 **LF 换行 + UTF-8 中文** 写的。cmd.exe 读 LF 换行的批处理会逐字符错位：
`chcp 65001` 之后再遇到中文，它把下一行的 `echo` 从中间开始解析，于是 `cd /d "%~dp0.."` 的引号配对也错了，
报出来的错误看起来和真实原因毫无关系。**批处理文件必须 CRLF 且纯 ASCII。**

### 修法（三层，防止再犯）

1. `interface/start_gui.bat` 重写：纯 ASCII（中文提示交给 Python 打印）+ CRLF + 补 `-X utf8`。
2. 新增 `.gitattributes`：`*.bat`/`*.cmd`/`*.ps1` 强制 `eol=crlf`，避免 checkout 后又变回 LF。
   （本仓库 `core.autocrlf=false`，所以之前按字节原样存进了 LF。）
3. 新增 `tests/test_bat_scripts.py` **4 条**：`.bat` 不许含非 ASCII 字节、必须 CRLF、
   引用的 `.venv\Scripts\python.exe` 必须存在、仓库里至少有一个 `.bat`。
   以后谁再写坏，测试直接红，不用等用户双击才发现。

### 其余 5 个 .bat 一并转成 CRLF

`run_benchmark.bat`、`run_speed_test.bat`、`run_train_speed.bat`、`run_train_gui.bat`、`tools/run_pipeline.bat`
（它们当初也是 LF，只是全 ASCII 侥幸能用，一并规范化）。

### 验证

- 真启动：`cmd /c interface\start_gui.bat --port 8799 --no-browser` → `GET /` 返回 **200**、
  页面 17,650 字节且含"掼蛋"，`GET /api/state` 返回 **200**；测完已关闭，端口已释放。
- 测试：**382 → 386**，全量 `386 passed in 21.64s`。

---

## 2026-11-04（19:20）— 训练进度网页 + 模型改为入库 + 382 测试

> 起因：负责人问"能不能做个显示实时训练进度的插件"，以及"为什么模型在 git 上找不到"。

### 新增 — 训练进度网页（`interface/train_monitor.html` + `tools/train_monitor.py`）

- 页面：大进度条（含轮内小格）、第几轮/共几轮、已用时间与**预计剩余**、速度、
  训练/验证的 loss 与准确率曲线、每轮明细表、显存占用；失败时页面标红并显示原因。
- 数据来源：`training/progress.py` 的 `ProgressWriter` **原子写**进度快照（先写 `.tmp` 再替换），
  每 0.5 秒最多写一次；网页每 0.8 秒读一次。**两个程序用文件通信**，
  所以网页晚开、刷新、关掉重开都不影响训练（这也是为什么不用进程间通信）。
- `training/train_bc.py` 新增 `--monitor <路径>`；`main()` 里训练异常会把快照标成 `failed`，
  并保留已经跑完的轮次，不会让页面永远停在"正在训练"。
- `tools/train_with_monitor.py`：单进程版，起网页线程 + 跑训练 + 结束后网页继续开着；
  `run_train_gui.bat` 双击即用（纯 ASCII）。
- 实测口径（本机、真实数据、`--epochs 3`）：第 15 秒显示 15.3%/剩余 50 秒/15,841 样本每秒，
  第 22 秒 27.3%/剩余 43 秒/15,897 样本每秒 —— 速度在第二、三轮保持一致（第一版按"本轮样本数"算，
  第二轮会掉到 1/N，已修）。

### 变更 — 模型改为入库

- `.gitignore` 删掉 `models/*.pt`。原因：22 个模型共 9.9 MB，却省掉"误覆盖就要重训 13 分钟"的风险；
  训练虽可重跑，但已训练好的权重本身就是实验产物。
- 背景事故：2026-11-04 18:47 的 batch 消融把 `models/bc_games_20261103_v3.pt` 覆盖成了 3 轮版本
  （原因：`train_bc(out_path=None)` 默认写到 `models/bc_<数据名>.pt`）。
  侧车 `.json` 已从 git 恢复，权重按原命令重训 40 轮还原（最佳第 38 轮、验证 0.7500，与覆盖前一致）。
  消融脚本已改为写 `.test_tmp/ablation/` 并事后删除。

### 测试 — 376 → 382

- 新增 `tests/test_train_monitor.py` **6 条**（进度写入/读回、失败标记保留历史、首次失败无旧文件、
  HTTP 页面与 JSON 接口、缺文件返回 404）。这些测试**不需要 torch**。
- 全量：**`382 passed in 20.47s`**。

### 文档

- README 6.7 增加"看实时训练进度（网页）"小节（命令、参数、原理、端口占用怎么办）。

---

## 2026-11-04（18:50）— 性能三项优化：batch 512 / 并行导出 / 组批预取 + 376 测试

> 只改训练与导出链路，**不改规则**。目标：把「重采重导重训」的等待时间压下来（租机暂缓，先把已有机器用满）。

### 工具 — `tools/batch_ablation.py`（新增）

- 同一份数据、同一 seed，只变 batch，跑固定轮数，输出每档的墙钟/轮均/样本每秒/验证一致率。
- 命令行：`--batch-sizes 64,128,256,512`、`--epochs`、`--prefetch`、`--lr-scale fixed|linear`、`--out`。

### 结果 — E20 batch 消融（3000 局 v3 数据，3 轮）

| batch | 墙钟 | 轮均 | 样本/秒 | 验证一致率 |
|---:|---:|---:|---:|---:|
| 64 | 78.4 s | 26.1 s | 11,922 | 0.6226 |
| 512 | 24.3 s | 8.1 s | 38,444 | 0.6061 |

- 吞吐 **3.22×**（组批预取开启后 **3.41×**）；计算时间降 5.8×，组批时间基本不变，
  所以 batch 512 时组批占了四成——这就是 E21 之后仍要接 prefetch 的原因。
- 3 轮短程精度随 batch 略降（更新次数少 8 倍）；按线性调 lr 也补不回来。
  **长程 40 轮对照未做**（已登记为待办），所以默认 batch 仍是 64，只是现在可以选。

### 工具 — `tools/parallel_export.py`（新增）

- 按对局 id **排序后切连续区间** → 多进程重放导出 → 按序合并；行序与单进程完全一致，可逐位比对。
- 5000 局：单进程 **1,335 s（22.3 min）** → 8 分片 **215 s（3.6 min）**，**6.20×**。
- 300 局：62.6 s → 17.5 s（3.58×）；产物 10 个数组逐位一致。

### 修复 — `training/merge_datasets.py` 局号偏移翻倍（真 bug）

- 原代码先 `part += offset` 再用 `part.max()` 推下一个偏移，导致每合并一份偏移量翻倍，
  合并后 `game_index` 出现空洞、元数据「局数」翻倍（不影响训练正确性，但会误导统计）。
- 改为先取 `local_max` 再加偏移；元数据改用 `len(unique(game_index))`；
  补两条回归测试（`test_merge_renumbers_game_index_contiguously` 等）。

### 训练 — `training/train_bc.py` 接入组批预取

- 新增 `_iter_prepared(batches, data, prefetch)`：`prefetch<=0` 同步组批，
  否则起后台线程用 `queue.Queue(maxsize=prefetch)` 预取；**子线程异常会回传主线程抛出**。
- CLI 新增 `--prefetch`（**默认 2**），checkpoint 里记录该值。
- A/B（3 轮）：batch 64 **+9.4%**（78.4→71.7 s）、batch 512 **+15.6%**（24.3→21.0 s）；
  验证一致率与 loss **完全不变**（逐位相同），证明只是把等待藏到了别的线程。

### 测试 — 370 → 376

- 全量：**`376 passed in 24.22s`**。新增：merge 局号 2 条、prefetch 一致性 1 条、prefetch 异常透传 1 条、
  parallel_export 切分 2 条。

### 文档

- `docs/EXPERIMENTS.md` 新增 **E20**（batch 消融）与 **E21**（并行导出，含 Amdahl 分析与上面那个 bug 的根因）。
- `README.md` 6.3 补并行导出用法；第 10 节新增**纪律 9**：不要用 PowerShell 的
  `Get-Content | Set-Content` 改含中文的源码（2026-11-04 曾把 `tools/parallel_export.py` 整成乱码）。

---

## 补记：2026-11-03 ～ 2026-11-04 白天（本文件漏记的部分）

> 这段工作都在 `docs/EXPERIMENTS.md` 与 `docs/SESSION_2026-11-03.md` /
> `docs/SESSION_2026-11-04.md` 里逐条有记录，这里只补上 CHANGELOG 应有一行摘要。

- **11-03｜规则**：连对改为**恰好 3 对**、飞机改为**恰好 2 组**；允许压队友；逢人配可当自身那张牌。
  （依据见 `docs/RULES.md` 第 11 节）
- **11-03｜数据**：定稿规则下重采 5000 局 / 478,895 决策；旧数据归档 `training/data/_invalid_pre_fix/`。
- **11-03｜策略**：BC（v2 198 维）验证 0.7562、对启发式 51.50%；价值网络 AUC 0.6351；
  一步前瞻为**负结果**（top3 34.50% / top5 26.00%，`top_k=1` 对照组与基线逐局一致证明管线无 bug）。
- **11-03｜编码器 v3**：258 维（新增最近 6 手历史、团队进度、已出炸弹、手牌结构）；
  BC 对启发式 53.00%，价值网络 AUC 0.6997，但前瞻仍差（16.50%）→ 记 E12/E13 与负结果。
- **11-04｜性能**：GuanDan Benchmark v1（`tools/benchmark_suite.py`，五模块 + `--compare` 基线）；
  CPU 扩展性 4 进程 2.05× 封顶（E16）；roofline 证明训练只用到 1.55% 算力、瓶颈是 kernel launch（E19）。
- **11-04｜文档**：`docs/HARDWARE.md`、`docs/RENT_PLAN.md`（租 1×4090 验证机方案）、
  `docs/PAPER_OUTLINE.md` 定位改为「不完全信息博弈 + RL」。
- **11-04｜仓库**：推送到 GitHub（`release` → `main`），`.gitignore` 排除数据与大文件，历史瘦身。

---


> 只改文档，不改任何 `.py`。本轮在阶段 5 收口之后，并行的「本地部署」也落了地。

### 新增 — `interface/`（本地网页版人机对战）

- `interface/web_server.py`：**只用标准库 `http.server`** 的本地服务，只监听 `127.0.0.1:8765`；
  CLI：`--level 7` / `--port 8899` / `--no-neural` / `--model 路径`。
- `interface/index.html`：单文件前端，原生 JS，**无框架、无 CDN、不联网**。
- `interface/start_gui.bat`：双击启动服务并自动开浏览器。
- `interface/README.md`：用法与设计约束（负责人撰写，勿改）。
- **设计要点**：玩家固定 0 号位（A 队）、队友 2 号、对手 1/3 号；
  **全部状态在服务端**，浏览器只提交「出哪几张」，由 `GameState.play()` 校验，
  改前端或直接发 HTTP **都绕不过规则**；AI 默认取 `models/` 下最新模型
  （当前 `bc_v7_5000_40ep.pt`），**加载失败自动退回启发式**。
- **已知限制**：单用户（多标签页共用同一局）、无动画音效、无对局回放界面、
  AI 强度取决于加载的模型（目录里有对照用的差模型）。

### 测试 — 316 → 324

- 新增 `tests/test_web.py` **8 条**端到端测试（起本地端口跑 HTTP，
  其中一条通过真实 HTTP 把一整局打完；不需浏览器、不需 torch）。
- 全量结果：**`324 passed in 12.60s`**（0 失败）。
- 分文件：patterns 49 / wildcards 52 / game_state 44 / encoder 37 / cli 25 /
  training 20 / data_pipeline 19 / level 19 / **web 8** / compare 18 / legal_moves 18 / ranks 15。

### 路线图 — 阶段 8 由「未开始」改为「🟠 部分完成」

- 已可用：离线人机对战（服务端 + 单页前端 + 一键启动 + 8 条端到端测试）。
- 还差：模型管理与联赛、对局回放界面、打包/安装包。

### 文档 — 同步

- `README.md`：目录树补 `interface/` 四个文件与 `tests/test_web.py`；测试数 324
  （无 torch 时 304）；**新增 6.8 人机对战界面**（启动命令 3 种 + 设计约束 + 已知限制 +
  `pytest tests/test_web.py -q`）；复现章加「6b) 只跑界面测试」；路线图阶段 8 → 🟠 部分完成；
  未实现表把「图形界面」改为只差「模型管理与联赛 / 对局回放界面」。
- `docs/STATUS.md`：测试 324 / 12.6 秒；**新增 2.6 人机对战界面**（组件、用法、设计约束、限制、未做）；
  2.5 的界面行改为指向 2.6；路线图阶段 8 → 🟠 部分完成。
- 本文件：新增本条。

---

## 2026-11-02（23:10）— 阶段 5 收口：行为克隆追平老师（对启发式 51.50%）

> 只改文档，不改任何 `.py`。本条目把「27.50% / 还没追上」的旧结论整体替换为实测新结果。

### 测试 — 305 → 316 → 324

- `tests/test_training.py` 由 9 条增至 **20 条**：新增 npz 合并（`merge_datasets`）2 条、
  等价组损失 / 混合损失 9 条（含数值正确性与退化场景）。
- 本轮收尾时并行落地的 `tests/test_web.py`（8 条，人机对战 HTTP 端到端）把总数推到 **324**。
- 全量结果：**`324 passed in 12.60s`**（0 失败；收盘时为 316，随后 Web 测试落地）。
- 分文件：patterns 49 / wildcards 52 / game_state 44 / encoder 37 / cli 25 /
  data_pipeline 19 / level 19 / **training 20** / **web 8** / compare 18 / legal_moves 18 / ranks 15。
- 无 torch 时自动跳过 20 条 → 显示 `304 passed`（预期行为）。

### 工具 — 新增 npz 合并器

- `training/merge_datasets.py`：把多份导出好的 npz 合并成一份（`--out` 指定输出）。
  唯一容易错的地方是 **`cand_offsets` 必须整体平移**，否则后一份数据的候选会指到前一份区间。
  合并时会同时拼接 `cand_groups`（等价组），供 group/mixed 损失实验使用。
- `requirements.txt` **已补 `torch==2.11.0`** 与 cu128 安装说明（之前那条「torch 未写入」的待补账已清）。

### 数据 — 3000 局 + 合并 5000 局

- `training/data/games_20261102_222451.*`：**3000 局 / 275,328 样本**，
  平均候选 23.24、最大候选 2014、过牌率 57.74%、平均步数 91.78；
  采集约 17 分钟，导出约 9 分钟。
- `training/data/merged_5000.npz`：2000 + 3000 局合并，**5000 局 / 459,895 样本**，
  平均候选 23.18、最大候选 2014、无选择样本占 40.1%（保留 ≥2 候选 275,471 条）。
- 300 局（28k）、2000 局（185k）两份保留，作为对照与冒烟。

### 训练结果 — 行为克隆追平老师

| 模型 | 局数 | 轮数 | 验证一致率 | 对启发式 | 对随机 |
|---|---:|---:|---:|---|---|
| v1 | 300 | 12 | 0.714\* | 8.33%（120 局） | — |
| v2 | 2000 | 20 | 0.594 | 25.75%（400 局） | 76.67%（120 局） |
| v6 | 5000 | 20 | 0.684 | 39.75%（400 局） | 85.00%（400 局） |
| **v7（参考模型）** | **5000** | **40** | **0.728** | **51.50%**（400 局，CI 46.61–56.36）<br>52.00%（独立种子 400 局）<br>55.00%（打 7，200 局） | **91.25%**（400 局，CI 88.07–93.64） |

\* v1 的 0.714 被无选择样本抬高，不可比。对照：启发式对随机 88.00%（200 局）。

- **分桶一致率（v7，验证集 27,725 条）**：
  `2: 0.990 / 3–5: 0.815 / 6–20: 0.697 / 21–100: 0.560 / 101+: 0.429`
  （2000 局对照：`0.910 / 0.747 / 0.553 / 0.356 / 0.234`）。
  → **加数据时最难的那一桶涨得最多**（101+ 从 0.234 到 0.429）。
- 训练成本：v7 40 轮约 **591 秒（≈10 分钟，GPU）**；评估约 **242 ms/局**。

### 方法论 — 一条旧结论被推翻，一条负结果被记档

1. **更正：「训练轮数不是瓶颈」是错的。**
   轮数与数据量**耦合**：2000 局时 40 轮过拟合（25.75% → 23.33%，验证 loss 1.82 → 2.09）；
   5000 局时同样 40 轮有效（39.75% → 51.50%，验证 loss 仍在降）。
   正确说法：**轮数能不能加，取决于数据量**。
2. **负结果：把花色排列当等价答案不奏效。**
   置换等价损失（`--loss group`）19.25%（配对 400 局，McNemar 精确双尾 **p = 0.027**，显著更差）；
   混合 `ce + λ·group`：λ=0.1 / 0.3 / 0.5 → 18.00% / 25.75% / 25.25%，**均不优于纯交叉熵**。
   原因：**花色不是噪声**（影响逢人配与同花顺）。默认仍是 `--loss ce`，实现保留作对照。

### 定性 — 追平不等于超过

- 行为克隆**追平**启发式老师（51.50%），对随机 91.25%；**仍不是强化学习产物**，
  没有自我对弈、没有 Monte Carlo 回报、没有 SDMC。
- BC 的上限就是老师：继续堆数据/轮数只会向 50% 收敛。**要更强必须进入阶段 6。**
- 阶段 5 由 🟠 改为 ✅ **基本完成**；阶段 6 由「未开始」改为
  「❌ 未开始，但**入口条件已满足**（BC 已追平老师），可以开始」。
- 纪律保留：**不许说「AI 已学会打掼蛋」或「超过老师」**；准确表述是「追平启发式基线」。

### 规则 — Q13 补充实测论据（不改行为）

- RULES.md **Q13**（候选空间是否压缩）更新：加数据已把 101+ 桶从 0.234 抬到 0.429，
  说明**裁候选不是唯一出路**；但裁候选能降低后续自我对弈的采样成本，仍值得做。
  另把「花色等价合并会掉点（p=0.027）」写进 Q13，提醒不要用「合并花色」当压缩手段。

### 文档 — 同步

- `README.md`：进度改为「阶段 5 基本完成（BC 追平老师）」；三表更新为 v7 模型与 4 份数据集；
  目录树补 `merge_datasets.py`、`models/` 8 个模型；环境章去掉「torch 未写入」；
  **6.7 整节重写**（模型对比表含 v6/v7 与对随机、v7 分桶对照表、成本、三条方法论结论、阶段 5 结论）；
  复现章改为 3000 局 + 合并 + 40 轮 + 200 组评估；路线图阶段 5 ✅、阶段 6 入口条件满足；
  纪律新增「追平≠超过」「负结果必须留档」。
- `docs/STATUS.md`：测试 316；2.5 补合并工具与 v7；3.2 改 316/20 条；
  4.11 改为「仍是短板但已被数据缓解」；4.12 换成 v7 对照表；**4.13 旧结论更正为「轮数×数据耦合」**；
  4.14 补三份数据的无选择样本比例；4.15 的 checkpoint 提醒改为「v3/v4/v5 是故意做差的对照」；
  **新增 4.16 负结果（等价/混合损失）**；5.1 加 3000 局与 merged_5000 表；**5.4 整节重写**；
  「重要提醒」改为「51.50% 是追平不是超过」；六、路线图与下一步改为「收规则尾巴 → 进阶段 6」；七、复现更新。
- `docs/RULES.md`：Q13 补实测论据与负结果。
- 本文件：新增本条。

---

## 2026-11-02（22:05）— 阶段 5 第一个基线：行为克隆 + 305 测试 + 2000 局数据集

> 只改文档，不改任何 `.py`。本条目记录「神经网络基线跑通」之后的同步。

### 环境 — 装上 PyTorch（CUDA）

- `torch 2.11.0+cu128` 已装进项目 `.venv`，`torch.cuda.is_available() == True`
  （RTX 5060 Laptop，走 CUDA 12.8 轮子）。
- ⚠️ **`requirements.txt` 还没更新**（仍是 `numpy==2.5.4` + `pytest==9.2.0`，无 torch）。
  换机器重建环境时必须按 README 5.2 单独装 torch。这是一条待补的小账。

### 测试 — 296 → 305

- 新增 `tests/test_training.py`（**9 条**）：Dataset 切分/补边/剔除、模型前向与 mask、
  训练与加载冒烟。用 `pytest.importorskip("torch")` 保护——
  **没装 torch 的机器上会自动跳过，显示 `296 passed`**，这是预期行为。
- 全量结果：**`305 passed in 8.14s`**（0 失败）。
- 分文件：patterns 49 / wildcards 52 / game_state 44 / encoder 37 / cli 25 /
  data_pipeline 19 / level 19 / **training 9** / compare 18 / legal_moves 18 / ranks 15。

### 训练 — 新增四个模块 + 一个策略

- `training/dataset.py`：加载 npz、**按局切分**（防同局样本泄漏到验证集）、
  **按批内最大宽度补边**（候选数相近的排一起）、剔除「只有 1 个候选」的样本。
- `training/model.py`：`CandidateScorer` = state MLP(198→256→128) +
  candidate MLP(65→128) + score head（逐候选打分，mask 掉非法）+ value head（预测本队是否头游）。
- `training/train_bc.py`：行为克隆训练脚本（CLI：`--epochs/--batch-size/--min-candidates/--value-weight`）。
- `training/evaluate_neural.py`：神经网络策略的成对同种子 + 换座位评估。
- `players/neural.py`：`NeuralPolicy`（argmax，确定性），注册进 `STRATEGY_FACTORIES`。
- `models/`：`bc_games_20261102_212830.pt`（v1）、`bc_games_20261102_214537.pt`（**v2 参考**）、
  `bc_v3_40ep.pt`（过拟合对照），各带同名指标 JSON；`models/README.md` 由负责人撰写。

### 数据 — 第二份数据集（2000 局）

- `training/data/games_20261102_214537.*`：**2000 局 / 184,567 条决策样本**，
  平均候选 23.09、**最大候选 1601**、过牌率 57.71%、jsonl 78.1 MB、npz 30.89 MB；
  采集约 11 分钟，导出（含重放校验）约 6.0 分钟。
- 300 局数据集保留（`games_20261102_212830.*`），作为冒烟 / 对照。
- 本人复核：无选择样本（仅 1 个候选）占 **40.2%**（300 局那份是 39.3%）。

### 训练结果 — 行为克隆（三组，含失败对照）

| 版本 | 数据 | 配置 | 验证一致率 | 对启发式(120 局) | 对随机(120 局) |
|---|---|---|---|---|---|
| v1 | 300 局 / 27,794 | 12 轮 | 0.714\* | 8.33% | — |
| **v2（参考）** | **2000 局 / 184,567** | **20 轮** | **0.594** | **27.50%**（95% CI 20.30–36.09%） | **76.67%**（95% CI 68.34–83.33%） |
| v3 | 2000 局 | 40 轮 / batch 128 | 0.581 | 23.33% | — |

\* v1 的 0.714 被「只有唯一选择」的样本抬高，不可与 v2/v3 比较。

- **分桶一致率（v2，验证集 11,225 条）**：
  2 候选 0.910 / 3–5 0.747 / 6–20 0.553 / 21–100 0.356 / **101+ 0.234**。
  → 候选越多（多为领出）越接近瞎猜，这是最大短板。
- **成本**：训练 20 轮 **113 秒**（99,194 条训练样本 / 1550 批，GPU）；
  评估 120 局约 **29 秒**（242 ms/局）。

### 方法论 — 两条教训（已写进 STATUS 4.13 / 4.14）

1. **整体一致率会被无选择样本抬高**：默认 `--min-candidates 2`，
   2000 局训练集 166,055 → 99,194 条。报一致率必须注明是否剔除。
2. **训练轮数不是瓶颈**：40 轮 vs 20 轮，验证 loss 1.82 → 2.09、胜率 27.5% → 23.3%，
   是过拟合。瓶颈在数据量与候选空间规模（最大 1601 个候选）。

### 定性 — 这不是强化学习

- 行为克隆只是**模仿启发式**，理论上限就是启发式本身；目前对启发式 27.50%，
  **还没追上老师**。不存在自我对弈、Monte Carlo 回报、SDMC。
- 文档里统一表述为「行为克隆基线」，**不许**写「AI 已学会打掼蛋」。

### 规则 — 待确认清单新增 1 条（不改行为）

- RULES.md **Q13**：**候选空间是否需要在生成阶段压缩/裁剪**（最大 1601~1635 个候选，
  含「真实牌已齐仍用逢人配替换」的等价冗余）。这是当前 BC 的最大瓶颈，需负责人拍板。

### 文档 — 同步

- `README.md`：环境章改为 torch/CUDA；完成度三表加入 2000 局数据集、Dataset/Model、
  行为克隆、神经网络策略；目录树补 5 个新文件与 `models/`；新增 **6.7 训练与评估神经网络**
  （三组实验 + 分桶表 + 成本 + 三条口径）；「如何复现」扩成 A 快速路径 / B 神经网络路径；
  路线图阶段 5 转 🟠；纪律新增「不许把行为克隆说成学会打牌」「一致率必须说明是否剔除」
  「评估必须写 `--level`」；疑难点补 torch/CUDA/显存/checkpoint 四条。
- `docs/STATUS.md`：测试 305；2.2/2.3/2.5 补神经网络与 2000 局；新增 4.12（候选越多越瞎猜）、
  4.13（轮数不是瓶颈）、4.14（一致率被抬高）、4.15（评估三个坑），4.11 改为「已缓解但仍是短板」；
  新增 5.4 神经网络基线（三组 + 分桶 + 成本）；「重要提醒」扩到 6 条；路线图阶段 5 转 🟠；
  下一步改为「收规则尾巴 / 把 BC 做强 / 工程小账」；第七章扩成快速路径 + 神经网络路径。
- `docs/RULES.md`：新增 Q13。
- 本文件：新增本条。

---

## 2026-11-02（21:45）— 三阶段收口：296 测试、300 局数据集、两处工具缺陷修复

> 本条目记录「并行开发全部落地 + 实验跑完」之后的最终同步。
> 只改文档，不改任何 `.py`。

### 测试 — 295 → 296

- `tests/test_level.py` 由 18 条增至 **19** 条（`test_wildcards.py` 保持 52 条）。
- 全量结果：**`296 passed in 5.83s`**（0 失败）。
- 分文件：patterns 49 / game_state 44 / encoder 37 / cli 25 / data_pipeline 19 /
  level 19 / compare 18 / legal_moves 18 / ranks 15 / wildcards 52。

### 工具 — `main.py collect` 参数透传修复

- 修复前：`python main.py collect --games 2 --check` → `error: unrecognized arguments`（退出码 2）。
- 修复方式：在 `main()` 里把 `collect` 提到顶层 `parse_args` **之前**拦截，与 `evaluate` 同一处理，
  剩余参数原样透传给 `training.collect_data.main(argv=...)`。
- 实测：`main.py collect --games 2 --out <临时路径>` → 打印
  `[提示] 调用 training.collect_data.main(argv=[...])`，退出码 0，产出 jsonl + manifest。
- 遗留：`main.py` 帮助文案仍写 `--num-games`，实际参数是 `--games`（纯文案问题）。

### 数据 — `check_dataset.py` 重写为 v2 结构校验器

- 修复前它读 v1 的 `training_data_*.jsonl` 与 `state` / `candidate_actions`，对 v2 数据完全无效。
- 现在读 `training/data/games_*.jsonl` 的 `decision` / `game` 两种记录，校验：
  字段齐全、同局内 `seed`/`level`/`policy` 一致、名次是 `0..3` 排列、`team_rank` 与实际名次一致、
  `selected_index` 在范围内、`pass`/`play` 与 `action` 自洽、手牌总数 ≤ 108、`hand` 长度与 `hand_counts` 一致。
- **分工不变**：结构校验归 `check_dataset.py`；完整语义校验（重放 + 候选重算 + 标签对齐）归 `export_dataset.py`。
- 实测（300 局文件）：`对局：300   决策：27794`、`结构校验通过。`

### 数据 — 正式数据集采完（今日核心产出）

- 文件：`training/data/games_20261102_212830.jsonl`、`.manifest.json`、
  导出 `games_20261102_212830.npz` + `.meta.json`。
- **300 局 / 27,794 条决策样本**；四名启发式自对弈；level 按 2..A 轮转（13 个级牌全覆盖）。
- 出牌 11,800 / 过牌 15,994（过牌率 **57.5%**）；平均步数 **92.65**。
- 平均候选 **23.21**，**最大候选 1635**。
- 名次分布 1:5825 / 2:6888 / 3:7633 / 4:7448；
  升几级分布 0:14520 / 1:3653 / 2:6594 / 3:3027；队伍头游 A 152 / B 148。
- 状态 198 维 / 动作 65 维；采集约 51.5 s，导出（含逐局重放校验）约 58.4 s，`problems: []`。
- ⚠️ 新风险已记入 `docs/STATUS.md` 4.11：最大候选 1635，训练时**不能**按全局最大宽度补边
  （3 万样本约 3.2 GB），要按 batch 内实际最大宽度补或按候选数分桶；
  `export_dataset.pad_candidates(..., max_width=...)` 已支持。

### 评估 — 基线全部重测（替换所有旧数字）

- 启发式 vs 随机：**176 / 200 = 88.00%**，95% Wilson **[82.77%, 91.80%]**；
  坐 A 队 90/100、坐 B 队 86/100；成对结果全胜 78 / 一胜一负 20 / 全负 2。
- 平均 **116.96** 步；200 局总耗时 **17.67 s**（88.4 ms/局）。
- 逐局明细：`evaluation/head_to_head_20261102_2131.csv`（200 行）；
  另有 `_2121` / `_2125` / `_2128` 三次冒烟/中间结果，**不作为基线**。
- bench 20 局：平均 **96.95** 步、**109.2 ms/局**（min 77.0 / median 102.2 / max 148.1）。
- 口径不变：仍是「头游所在队获胜」，**不是完整升级赛胜负**，对手是随机策略而非人类高手。
- 旧 README 的 94.5% / 83% / 50:50 系三套不同旧规则下的数字，已确认不可复现，继续不引用。

### 规则 — 待确认清单补充 3 条（不改变已实现行为）

- RULES.md **Q3** 新增：
  8. 多牌型解释优先级（炸弹 > 同花顺 > 连续飞机 > 连对 > 顺子 > 三带二 > 三张 > 对子 > 单张）；
  9. 两张逢人配组成对子时按级牌对子牌力 15；
  10. 生成器是否可裁掉「真实牌已齐仍用逢人配替换」的冗余序列候选。
- Q2 保留：级牌在顺子/连对/连续飞机中按自然牌力（确认表无此句，只能写「已实现、细则待追认」）。
- 以上均为**待负责人确认**，代码行为未改动。

### 文档 — 同步

- `README.md`：测试数 296；`check_dataset` 改为 v2 并调整分工说明；数据集表；
  基线数字整表替换；新增「七、如何复现今天这套实验」（6 条命令 + 预期关键行）；路线图第 3 阶段转 ✅。
- `docs/STATUS.md`：测试 296、5.1/5.2/5.3 三张数字表、4.3 与 4.7 标为已修复、新增 4.11 规模风险、
  第 3 阶段转 ✅、下一步计划改为「收规则尾巴 → 开阶段 5」。
- `docs/RULES.md`：Q3 补 3 条待确认项。
- 本文件：新增本条。

---

## 2026-11-02（晚间）— 文档重写 + 规则表 v2 + 测试网

### 文档 — 全量重写 README，新增三份文档

- `README.md` 推翻重写：旧版（V1.0，2026-11-02 01:31）有多处与代码不符，
  详见下面「旧 README 与代码不符清单」。新版以代码和测试为唯一依据。
- 新增 `docs/RULES.md`：确认表原文照抄 + 逐条实现核对 + 12 条待确认清单。
- 新增 `docs/STATUS.md`：完成度看板、测试数量、9 项已知缺陷、实测性能数字、8 阶段路线状态。
- 新增本文件 `CHANGELOG.md`（此前项目没有变更日志）。

### 规则 — 规则表 v2 落地（依据：项目负责人 2026-11-02 确认的 13 条）

- 牌力改为 **2 最小**（旧代码曾把 2 排在 A 之后），唯一来源收敛到 `game_engine/ranks.py`。
- 顺子：恰好 5 张、可含 2（只能最小）、不含王、A2345 不成立、合法顺子 **9 种**。
- 连对：≥2 对连续、可含 2、不含王、按最大对子比较、**张数必须相同才能互压**。
- 连续飞机：≥2 组连续三张，**不允许带对子**（`33344455`、`3334445566` 非法）。
- 三带二：单组三张 + 一对（`33322` 合法；`3332`、`33345` 非法）。
- 炸弹：4~8 张同点数；`4炸 < 同花顺 < 5炸 < 6炸 < 7炸 < 8炸`；**四王炸不存在**。
- 不接风：出完牌后牌权按顺序给下一家。
- 级牌：点数上浮到 A 与小王之间（`LEVEL_VALUE = 15`），`level` 参数透传到
  `patterns` / `compare` / `legal_moves` / `game_state` / `players/heuristic`。
- 逢人配（红桃级牌万能牌）：**新增** `game_engine/wildcards.py`（识别、拆分、缺口枚举、可行拆分），
  并接入 `patterns.py::_analyze_with_wildcards` 与 `legal_moves.py::_generate_wildcard_candidates`。
  随后补上 `tests/test_wildcards.py`（52 条）；但细则仍未经负责人确认
  （RULES.md Q2/Q3），因此记为「已实现、细则待追认」，**不算规则已定**。

### 引擎 — 模块重组

- 新增 `game_engine/ranks.py`（牌点/牌力/序列窗口的唯一真理源），
  删除了 `patterns.py`、`players/heuristic.py`、`training/state_encoder.py` 里各自维护的重复点数表。
- 新增 `game_engine/compare.py`（`compare_cards` / `can_beat` / `bomb_power`），
  炸弹阶梯用强度表实现（4炸=40、同花顺=45、5炸=50…8炸=80）。
- `patterns.py` 牌型 id 改为稳定英文（`single`/`pair`/…/`bomb`），中文名只用于显示。
- `legal_moves.py` 区分为「枚举花色」与「只取规范解」两类模板（连对/飞机取规范解，控制组合爆炸）。

### 测试 — 从 0 到 144，再增长到 295

- 新建 `pytest.ini`（`testpaths = tests`、`-p no:cacheprovider`）与 `tests/` 测试网：
  `test_ranks.py` / `test_patterns.py` / `test_compare.py` / `test_legal_moves.py` / `test_game_state.py`。
- 2026-11-02 白天基线：**144 个测试全绿**（`144 passed in 2.91s`）。
- 当晚并行开发追加 `test_encoder.py`（37 条）与 `test_cli.py`（25 条），
  总数变为 **206**；随后又新增 `test_wildcards.py`（52）、`test_level.py`（18）、`test_data_pipeline.py`（19），最终 **295 passed in 5.98s**。
- 过程中 `test_cli.py::test_evaluate_json_summary` 曾抓到真实缺陷（`pairs` 键冲突），
  修好后转绿——这是「测试先于修复」的一个正面例子。
- `test_game_state.py` 增加牌数守恒（20 个种子）与启发式自对弈完整性（10 个种子）不变式测试。
- 盲区已补：新增 `test_wildcards.py`（52 条）覆盖逢人配，`test_level.py`（18 条）覆盖级牌，`test_data_pipeline.py`（19 条）覆盖采集/导出链路。\n- ⚠️ 教训：当晚并行开发期间出现过「单独跑通过、全量跑失败」的瞬时状态（测试文件正在写入），\n  排查时先确认文件是否还在变动，再判断是产品缺陷。

### 数据 — 采集管线 v2

- 新增 `training/serialize.py`：牌 → `S3` / `S10` / `SJ` 的紧凑文本，落盘体积小且可读。
- 重写 `training/collect_data.py`（v2）：
  - 不再把每个候选动作的编码写进 JSONL（旧版 100 局 19 MB）；
  - 只记录「决策时刻可见信息 + 实际选择 + 完整名次 + 升级数标签 + level」；
  - 输出 `training/data/games_*.jsonl` + `.manifest.json`；
  - 新增 `--check` 可复现性自检（同 seed/level/策略两次产出逐字节相同），**已实测通过**。
- 新增 `training/export_dataset.py`：按 seed 重放整局、重算候选、重编码为 `.npz`，
  并把「候选数量 / 选中动作 / 当下手牌」与记录逐条比对，不一致立即报错。
- ⚠️ `training/check_dataset.py` 仍是 v1 格式校验器，与 v2 采集器不兼容（见 `docs/STATUS.md` 4.3）。

### 评估 — 新增评估器与基准

- 新增 `evaluation/head_to_head.py`：成对同种子 + 换座位、Wilson 95% 置信区间、
  策略注册表（`random` / `heuristic`，预留 `neural`）、单局步数上限保护。
- 新增 `evaluation/benchmark.py`：固定种子性能基准（min / median / max、ms/局）。
- ✅ 缺陷已修：`run_head_to_head` 里 `config["pairs"]` 与 `stats["pairs"]` 同名覆盖，
  导致 JSON 汇总的 `pairs` 变成字典、`test_evaluate_json_summary` 失败。
  修法是把统计键改名为 `pair_outcomes`；修复后该测试转绿（记录保留在 `docs/STATUS.md` 4.1）。
- `players/heuristic.py` 接入 `level`（`move_cost` / `evaluate_move` / `choose_move`），
  不再对级牌「视而不见」。

### 工具 — 统一命令行入口与依赖清单

- `main.py` 从 **0 字节空文件** 变为可用 CLI：`play` / `bench` / `evaluate` / `collect` / `test`。
- 新增 `requirements.txt`：仅 `numpy==2.5.4` + `pytest==9.2.0`（**明确不含 torch**）。
- ⚠️ 已知缺陷：`collect` 子命令不接受任何参数（顶层解析器先拒），
  实际可用写法是 `python -m training.collect_data --games N`。

### 编码器 — v1 → v2

- `training/state_encoder.py` 从 v1（状态 59 维 / 动作 26 维）升级为 v2（**状态 198 维 / 动作 65 维**）：
  保留花色（54 槽位）、已出牌池、级牌 one-hot、`pass_count`、相对座位（左/对/右/己）、
  过牌独立 flag；明确不读别家手牌牌面（防信息泄漏）。
- 旧 19 MB 数据集（58 维）因此作废，导出器会主动拒绝。

---

## 2026-11-02（凌晨）— 项目骨架首次落地

> 说明：这一天的早期没有变更日志，以下条目依据文件修改时间与代码内容补记，
> 细节可能不完整；如需精确历史，以文件时间戳为准。

- 新增 `game_engine/`：`cards.py`、`patterns.py`、`legal_moves.py`、`game_state.py`（四人对局、出牌、过牌、名次）。
- 新增 `players/heuristic.py`：第一版启发式（手牌结构代价 + 出牌代价 + 过牌判断）。
- 新增 `auto_game.py`（随机自对弈）与 `auto_game_heuristic.py`（启发式自对弈 + 写日志）。
- 新增 `replay/`：`game_logger.py`（JSONL 日志）、`inspect_log.py`、`analyze_game.py`（复盘统计）。
- 新增 `evaluation/`：`evaluate.py`（随机批量对局 + CSV）、`compare_strategies.py`（启发式 vs 随机）、
  `analyze_v2.py`（读 CSV 做稳定性分析）。
- 新增 `main.py`（**当时是 0 字节空文件**）、`README.md` V1.0。
- 建立 `.venv`（Python 3.13.17 + numpy 2.5.4 + pytest 9.2.0），**未安装 torch**。
- 新建空目录 `models/`、`interface/`（至今仍为空）。
- 当天旧 README 记录的实验数字（随机 100 局 A/B 各 50、启发式 83%、升级版 94.5%）
  **没有随仓库保存可复现的明细**，且生成于旧规则引擎，已在本次重写中停止引用。

---

## 旧 README 与代码不符清单（本次重写时核对，供追溯）

| # | 旧 README 的说法 | 代码实际 | 影响 |
|---|---|---|---|
| 1 | 状态向量 **58 维**、动作向量 **25 维**、牌型编码 **9 维**（第 8.1 / 8.2 / 十三节） | 重写前实测为 **59 / 26 / 10**（`PATTERN_TYPES` 含 `other` 兜底）；当晚 v2 起为 **198 / 65 / 9** | 维度写错会让数据集校验、模型输入层全部对不上 |
| 2 | 「当前点数顺序：3,4,5,…,A,2」（第 7.2 节），即 2 最大 | `ranks.py`：**2 最小**，A=14，级牌=15，小王=16，大王=17 | 与确认表直接冲突，是最严重的一处 |
| 3 | 目录结构里 `training/__init__.py`、`evaluation/results.csv` 存在；`tests/` 只有 `__init__.py`（第五节） | `training/` 下**没有** `__init__.py`；`results.csv` 是运行时产物；`tests/` 有 5 个测试文件 | 让人误判测试网不存在 |
| 4 | 目录结构**缺少** `compare.py`、`ranks.py`、`collect_data.py`、`check_dataset.py`、`analyze_v2.py`（第五节） | 这些文件都存在且是核心 | 接手者会漏读关键文件 |
| 5 | 「主要函数 `analyze_cards(cards)`, `get_rank(card)`」（第七节） | 没有 `get_rank`，实际是 `ranks.rank_of` | 按文档写代码会报 `ImportError` |
| 6 | 牌型表把「三带二」写成「飞机带对」，并说 `33355` 按飞机带对处理（第六节） | `33355` 是 `triple_pair`（三带二），与「飞机」无关；飞机是 `plane`（≥2 组连续三张） | 术语混乱会污染后续所有讨论 |
| 7 | 规则表没写「2 最小」「顺子恰好 5 张且共 9 种」「A2345 不算」「连对可含 2 / 不含王 / 同张数才能互压」 | 全部已在引擎和测试中实现 | 规则表不完整，无法作为验收依据 |
| 8 | 第六节 6.5 列出升级规则（升 3 / 2 / 1 级）并置于「必须严格遵循」之下 | 规则引擎**没有**升级赛；只在 `collect_data.py::upgrade_amount` 里作为数据标签出现，且未经确认表列入 | 容易被读成「已实现升级」 |
| 9 | 「第一版 `collect_data.py` 尚未验证，`encode_action()` 可能不支持过牌」列为待办（第九节） | `encode_action(None)` 早已支持；采集器已重写为 v2 并带可复现自检 | 待办过期，浪费接手者时间 |
| 10 | 第 7.7 节的实验数字（50/50、83%、94.5%） | 仓库内无对应明细存档，且来自旧规则引擎，**无法复现** | 与「不许虚报结果」的纪律直接冲突 |
| 11 | 全文没有提到 `pytest` 测试网、`level` 级牌参数、`pytest.ini`、CLI | 144→295 个测试、级牌已透传、`main.py` 已是完整 CLI | 严重低估了当时的完成度，也漏掉了最大资产 |

---

## 模板（复制下面这段来追加新条目）

```markdown
## YYYY-MM-DD — 一句话主题

### 规则 — 改了什么
- 依据：项目负责人 YYYY-MM-DD 确认（RULES.md R?-?）
- 影响：…

### 引擎 / 数据 / 评估 / 工具 — 改了什么
- …

### 测试 — 144 → 1XX
- 新增：`tests/test_xxx.py`（N 条）
- 结果：`pytest tests -q` → `XXX passed in X.XXs`

### 已知问题
- …
```
