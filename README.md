<div align="center">

# 远野家 · Tohno for Codex CLI & Antigravity CLI

**让琥珀、翡翠和秋叶轮流陪你写代码。**

[下载 ZIP](https://github.com/ComistryMo/tohno-codex/releases/download/v1.2.0/tohno-codex-v1.2.0.zip) · [Codex 安装](#codex-安装) · [agy 安装](#antigravity-cli-安装) · [彩色头像](#彩色头像) · [English](README.en.md)

<img src="preview/trio.gif" width="660" alt="琥珀比耶、翡翠害羞、秋叶侧目">

</div>

三行动态状态栏，运行在 **Codex CLI 或 Antigravity CLI 的交互终端**里。Zed、VS Code、Cursor、独立终端均可使用。无需编辑器扩展，无需 Python 第三方包。默认采用通用字符，支持彩色字体的终端可选精细像素头像。

![默认通用字符模式的三种角色，数据为示例](preview/text.png)

## Codex 安装

需要 **Python 3.9+** 和支持 MCP 自定义状态栏的 Codex CLI。使用 Codex CLI 0.180.0 完成了接口验证。用 `codex --version` 检查版本。旧版本若不认识 `tui.status_line_provider`，请先升级。

[下载并解压最新版本](https://github.com/ComistryMo/tohno-codex/releases/latest)，在包含 `install.py` 的文件夹中打开终端。也可以先用 Git 获取源码。

```sh
git clone https://github.com/ComistryMo/tohno-codex.git
cd tohno-codex
```

**Windows**

```powershell
py -3 install.py
```

**macOS、Linux 和 WSL**

```sh
python3 install.py
```

重新启动 `codex` 或运行 `codex resume`。初始为「远野家 · 三人轮值」。用 `/statusline` 打开状态栏设置，在提供方列表中选择角色。支持直接固定「翡翠 · 羞红脸」「秋叶 · 温柔一笑」或「琥珀 · 随任务切换」。

- 必须在**运行 Codex 的环境**中安装。使用 WSL、SSH 或容器时，在对应的 Linux 环境里执行安装命令。显示字体则安装在本地终端所在的电脑。
- 安装器通过绝对路径调用执行安装的 Python。推荐使用长期保留的解释器。如果换了 Python 路径，重新安装即可。
- 仅作用于 CLI 的交互界面。编辑器聊天面板、ACP 和 `codex exec` 有各自的输出方式。

## Antigravity CLI 安装

使用 Google Antigravity CLI 1.6.4 验证。下载并解压同一个 [ZIP 文件](https://github.com/ComistryMo/tohno-codex/releases/latest)，在仓库根目录中执行下列命令的第一行即可。Windows 请把 `python3` 换成 `py -3`。无需先装 Codex 版。

```sh
python3 install_agy.py
python3 install_agy.py --check
```

重新打开 `agy`，会看到三行状态栏。默认使用通用字符。使用[彩色头像](#彩色头像)时，安装字体并验证预览后，执行 `python3 install_agy.py --portrait font`。下面为彩色模式的模拟数据预览。

![Antigravity CLI 中的翡翠、秋叶和琥珀](preview/agy.png)

**选择角色和控制计时**

```sh
python3 install_agy.py --name "小雨" --character hisui
python3 install_agy.py --character house --focus-minutes 25 --break-minutes 5
python3 install_agy.py --portrait text
python3 install_agy.py --uninstall
```

- `house` 为轮值，`kohaku` 随任务切换，`hisui` 和 `akiha` 固定角色，`blush` 和 `soft` 分别固定脸红和浅笑。琥珀另有 `pixel`、`sunshine`、`oops`、`joy`、`sleepy`、`serious`、`shy`、`proud`、`puzzled` 九款。
- 套餐默认读取 agy 的 `plan_tier`。可通过 `--plan` 指定显示名。默认按窗口宽度排版，`--width 120` 可设置上限，`--width 0` 恢复自动。用 `--no-focus` 关闭专注钟，`--focus` 开启。
- 使用 [官方 statusLine 命令接口](https://antigravity.google/docs/cli/statusline/)。每次刷新仅读取 agy 传入的 JSON，输出三行 ANSI。刷新频率由客户端决定，空闲时画面可能暂停，下一次刷新时按实际时间更新。超过五分钟未收到数据时，独立专注钟重新计时。如已有旧版桌面计时器，可用 `--focus-file PATH` 指向其 `focus-state.json`，只读同步有效心跳。公开版的两套 CLI 默认分别计时。
- 按当前模型分别读取 Gemini 或第三方模型的 5 小时额度与周额度。两种额度各有进度、剩余量和重置倒计时。窄窗口会先收起进度条和倒计时，优先保留两份剩余量。不同模型池分别保存周额度采样。上下文比例取自 agy，分母可能是自动压缩阈值，窗口大小为报告的完整容量。本次缓存占比为本次缓存读取量占输入、缓存读取与写入三项合计的比例。速度为相邻活跃快照的输出增量估算。今日观测是本会话从首次采样以后累计的输入与输出增量。费用为接口给出的估算值。
- 安装器只修改 `~/.gemini/antigravity-cli/settings.json` 顶层的 `statusLine`，运行文件、偏好和原配置备份在其同级的 `statuslines/tohno/`。可用 `--agy-home PATH` 指定其他目录。旧命令脚本会保留。卸载时恢复原设置。若安装后手动删除或改写了 `statusLine`，请先恢复托管命令再运行卸载。
- 程序不使用邮箱或对话文件路径，不读取对话文件，不发送网络请求。用量缓存只保存数值和截短的会话 ID 摘要。备份可能包含私人设置，请勿公开。Codex 的压缩次数与工具日志统计只在 Codex 中提供，agy 会显示当前任务、子助手、产物和会话标题。

## Codex 三行里有什么

| 位置 | 内容 |
| --- | --- |
| 第一行 | 昵称、可选套餐文字、模型、工作目录、角色台词、专注计时和本地时间 |
| 第二行 | 上下文已用比例和窗口、5 小时与周额度剩余、各自的重置时间、输入输出 Token、净用量和会话趋势 |
| 第三行 | 任务进度、耗时、生成速度、缓存命中率、压缩次数、工具统计、会话名 |

按 Codex [实际返回的窗口时长](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/tui/src/chatwidget/statusline_state/account.rs) 自动显示 5 小时、每周或双额度。双额度模式下，两个百分比排在倒计时前方。只有一种额度的账号保留长进度条。无需填写套餐名，也无需手动开启。

周额度预测只使用 7 天窗口的数据，5 小时额度重置不会清空周记录。需要至少 3 个有效点、跨 2 小时、已用量上升至少 2 个百分点。等待期间会提示采样进度。预测只反映历史平均用量，使用强度会影响结果。窄窗口会截短右侧信息。

**专注钟**从状态栏第一次刷新开始计时。专注 25 分钟后休息 5 分钟，刚才值班的角色在状态栏里提醒你。休息结束按翡翠、秋叶、琥珀的顺序轮换。连续超过 90 秒没有刷新会重新开始专注。同一提供方进程共享计时，重启后重新开始。关闭专注钟后，轮值按本地时间每半小时切换。没有系统弹窗或开机自启。

## 彩色头像

![可选字体模式下的六种终端表情，数据为示例](preview/terminal.png)

共 **13 款表情、78 张关键帧**。Codex 版由 [Codex 控制刷新频率](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/tui/src/chatwidget/statusline_reader.rs)，通常约每秒一次。解压后打开 `index.html` 可以流畅播放、暂停或保存 GIF。

1. 将 [TohnoZed6.ttf](font/TohnoZed6.ttf) 安装到当前用户的字体库。字体族名称为 `Tohno Zed 6`，只包含头像图块。请保留原有等宽字体。
2. 在下方选择你使用的终端，把示例字段合并进现有设置。重启终端宿主，确保它重新加载字体。
3. 先执行 `python3 preview.py --font --animate`，看到五组完整的彩色头像后再执行 `python3 install.py --portrait font`，使用 agy 时把命令里的 `install.py` 换成 `install_agy.py`，然后重新启动对应 CLI。Windows 把 `python3` 换成 `py -3`。

<details>
<summary>VS Code、VS Code Insiders 和兼容的编辑器</summary>

在用户 `settings.json` 中设置 [terminal.integrated.fontFamily](https://code.visualstudio.com/docs/terminal/appearance)。可以把 Consolas 换成你已有的等宽字体。

```json
{
  "terminal.integrated.fontFamily": "'Tohno Zed 6', Consolas, monospace"
}
```

</details>

<details>
<summary>Zed</summary>

将这些字段合并至用户设置的 [terminal](https://zed.dev/docs/terminal) 对象。下面的文字字体适合 Windows，其他系统请把回退字体换成本机已安装的字体。

```json
{
  "terminal": {
    "font_family": "Tohno Zed 6",
    "font_fallbacks": ["Consolas", "Microsoft YaHei UI", "Segoe UI Symbol"],
    "line_height": { "custom": 1.25 }
  }
}
```

</details>

<details>
<summary>其他终端及远程连接</summary>

如果终端允许指定字体回退链，加入 `Tohno Zed 6`，并保留原有等宽正文字体。部分渲染器不支持 COLR/CPAL 彩色字形，或已将这些私用区码位分配给图标字体。如果预览出现问号、图标、黑块或明显错位，恢复原字体，使用默认通用字符模式。不同终端可以用同一个 Codex 配置，因此建议以所有常用终端都能显示的模式为准。

</details>

随时可以执行 `python3 install.py --portrait text` 或 `python3 install_agy.py --portrait text` 切回通用字符。**仅想体验普通版**可直接运行 `python3 preview.py --animate`，无需修改任何设置。

## Codex 自定义

以下各行可以单独执行。重复运行安装器会保留未指定的偏好。昵称默认 `Traveler`，套餐只是自定义显示文字，默认隐藏。所有设置在重新启动 Codex 后生效。

```sh
python3 install.py --name "小雨" --plan "Pro"
python3 install.py --focus-minutes 45 --break-minutes 10
python3 install.py --no-focus
python3 install.py --no-sessions
python3 install.py --sessions --focus
```

## Codex 本地数据与卸载

- 默认目录为 `~/.codex`，也支持 `CODEX_HOME` 或安装时传入 `--codex-home PATH`。安装器会在 `config.toml` 中注册本地 `tohno_statusline` 服务并切换状态栏。运行文件、`settings.json` 和原配置备份均在 `statuslines/tohno/` 下。备份可能含有你的私有配置，请勿上传。
- 状态栏通过标准输入输出和 Codex 通信，没有外部服务。默认只定位当前会话的日志，提取计时、用量和工具事件。可能缓存数值型周额度样本到 `weekly-usage.json`，不保存对话副本。选择 `--no-sessions` 可以关闭会话日志读取，部分统计会相应隐藏。
- 校验或卸载时使用安装时相同的 Python 和配置目录。卸载恢复原状态栏，保留个人偏好、备份和本地统计。可选字体和编辑器字体设置由用户自行管理。

```sh
python3 install.py --check
python3 install.py --uninstall
```

如果出现 `Status line unavailable`，先运行上面的检查，再用 `codex mcp get tohno_statusline` 核对运行路径。确认使用相同的 Codex 主目录并重启 CLI。如果已手动切换到别的提供方，安装器会阻止覆盖，先在 `/statusline` 选回远野家再卸载。

## 开发与测试

```sh
python3 -I -B -X utf8 -m unittest discover -s statusline
python3 -I -B -X utf8 -m unittest discover -s tests
```

仅重建字体和动图时需要 FontTools 和 Node.js 18+。在仓库根目录执行 `python3 -B font/build_living.py --export` 和 `node font/export_gifs.cjs`。

这是《月姬》的非官方同人项目。角色及原作相关权利归各自权利人所有。项目与 TYPE-MOON、OpenAI 及各编辑器厂商没有官方关联。
