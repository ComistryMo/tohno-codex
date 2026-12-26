# Tohno for Codex CLI & Antigravity CLI

[中文](README.md) · [Download](https://github.com/ComistryMo/tohno-codex/releases/latest)

A three-row status line with animated portraits of Kohaku, Hisui and Akiha from Tsukihime. The interface and dialogue are in Chinese. Use the same provider in Codex CLI inside Zed, VS Code, Cursor or a standalone terminal.

![Animated portraits](preview/trio.gif)

## Install for Codex CLI

Use Python 3.9+ and a Codex CLI version that supports MCP status line providers. The integration was verified with Codex CLI 0.180.0. No pip dependencies are needed.

Extract the release ZIP or clone this repository. In the extracted directory run the following commands. On Windows, use `py -3` in place of `python3`.

```sh
python3 install.py
codex
```

Use `/statusline` to switch between rotation, task-dependent expressions and fixed characters. The CLI displays model and workspace information, context, 5-hour and weekly quotas with independent reset times, tokens, task progress and speed when available. A 25-minute focus period starts automatically, followed by a 5-minute break with a reminder in the status line. A polling gap over 90 seconds restarts the focus interval. No desktop process is installed.

Quotas are detected automatically from the CLI data. Accounts with a single window show just that window. The weekly forecast never uses the 5-hour readings, and editing your plan label does not change which windows appear.

![Universal character mode](preview/text.png)

## Install for Google Antigravity CLI (agy)

The same ZIP includes a separate installer for [Antigravity CLI statusLine](https://antigravity.google/docs/cli/statusline/), tested with agy 1.6.4. No Codex installation is required. Run the first command in the extracted directory, then reopen agy. The remaining commands are optional. On Windows replace `python3` with `py -3`.

```sh
python3 install_agy.py
python3 install_agy.py --check
python3 install_agy.py --name "Mika" --character house
python3 install_agy.py --portrait font
python3 install_agy.py --uninstall
```

![Antigravity terminal with sample data](preview/agy.png)

Use `--character` with `house`, `hisui`, `blush`, `akiha`, `soft`, `kohaku` or one of Kohaku's nine poses. The installer changes only the top-level `statusLine` in `~/.gemini/antigravity-cli/settings.json`. Use `--agy-home` to override the location. Runtime files, settings and backups live in `statuslines/tohno/` under that directory. Keep backups private.

The CLI runs a short-lived command on state updates. Idle portraits and timers can pause between updates. An independent 25/5 clock restarts after a five-minute gap. Use `--no-focus` to turn it off, or `--focus-file PATH` to follow a compatible external focus-state file. The installer does not change the Codex provider or install any background process. Only numeric readings and truncated session ID hashes are cached. The command ignores the email and transcript path. Both 5-hour and weekly quotas follow the active model group. Narrow terminals prioritize the remaining percentages. Speeds and usage deltas are estimates from observed updates.

## Optional color font

The default uses ordinary Unicode characters. For the detailed portraits, install [Tohno Zed 6](font/TohnoZed6.ttf) on the machine displaying your terminal. Keep your existing monospace font for text. See the [VS Code and Zed settings](README.md#彩色头像). In a remote shell or WSL, install the Python provider on the machine running Codex. Editor chat panels and non-interactive commands use separate interfaces.

```sh
python3 preview.py --font --animate
```

If the preview renders correctly, run `python3 install.py --portrait font`, then restart Codex. For agy, use `install_agy.py` instead of `install.py`. If the terminal shows boxes or unrelated symbols, restore its font settings and use `python3 install.py --portrait text`. The CLI normally refreshes around once per second. Open `index.html` after extracting the ZIP to see all 13 GIFs at full speed.

![Optional font mode](preview/terminal.png)

## Codex preferences and removal

Run any of the commands below independently. Unspecified settings are preserved. The name and plan are display labels. Restart the CLI after changes.

```sh
python3 install.py --name "Mika" --plan "Pro"
python3 install.py --focus-minutes 45 --break-minutes 10
python3 install.py --no-focus
python3 install.py --no-sessions
python3 install.py --check
python3 install.py --uninstall
```

The installer uses `CODEX_HOME` or `~/.codex`. Override it with `--codex-home PATH`. It registers `tohno_statusline` in `config.toml` and copies its runtime under `statuslines/tohno/`. Use a stable Python installation. The provider uses local stdio. By default it reads the current session log for metrics and may cache numeric weekly samples. Use `--no-sessions` to skip log access. No prompt or response copies are saved by this provider.

Uninstall restores your previous selection and leaves preferences, numeric history and configuration backups in place. Keep your backups private. If you switched providers manually, select Tohno in `/statusline` before uninstalling.

This is an unofficial fan project. All characters belong to their respective rights holders. There is no affiliation with TYPE-MOON, OpenAI or any editor vendor.
