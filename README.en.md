# Tohno for Codex CLI

[中文](README.md) · [Download](https://github.com/ComistryMo/tohno-codex/releases/latest)

A three-row status line with animated portraits of Kohaku, Hisui and Akiha from Tsukihime. The interface and dialogue are in Chinese. Use the same provider in Codex CLI inside Zed, VS Code, Cursor or a standalone terminal.

![Animated portraits](preview/trio.gif)

## Install

Use Python 3.9+ and a Codex CLI version that supports MCP status line providers. The integration was verified with Codex CLI 0.180.0. No pip dependencies are needed.

Extract the release ZIP or clone this repository. In the extracted directory run the following commands. On Windows, use `py -3` in place of `python3`.

```sh
python3 install.py
codex
```

Use `/statusline` to switch between rotation, task-dependent expressions and fixed characters. The CLI displays model and workspace information, context, weekly quota and reset time, tokens, task progress and speed when available. A 25-minute focus period starts automatically, followed by a 5-minute break with a reminder in the status line. A polling gap over 90 seconds restarts the focus interval. No desktop process is installed.

![Universal character mode](preview/text.png)

## Optional color font

The default uses ordinary Unicode characters. For the detailed portraits, install [Tohno Zed 6](font/TohnoZed6.ttf) on the machine displaying your terminal. Keep your existing monospace font for text. See the [VS Code and Zed settings](README.md#彩色头像). In a remote shell or WSL, install the Python provider on the machine running Codex. Editor chat panels and non-interactive commands use separate interfaces.

```sh
python3 preview.py --font --animate
```

If the preview renders correctly, run `python3 install.py --portrait font`, then restart Codex. If the terminal shows boxes or unrelated symbols, restore its font settings and use `python3 install.py --portrait text`. The CLI normally refreshes around once per second. Open `index.html` after extracting the ZIP to see all 13 GIFs at full speed.

![Optional font mode](preview/terminal.png)

## Preferences and removal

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
