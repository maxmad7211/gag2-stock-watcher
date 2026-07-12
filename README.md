# 🌱 GAG2 Stock Watcher

A tiny, translucent desktop widget for Windows that watches the **Grow A Garden 2** shop and weather in real time, using the public [gag2.gg](https://gag2.gg) APIs — and plays a chime when the items or events **you** care about show up.


## Features

- 🪟 **Acrylic glass UI** — dark, translucent, blurred background (native Windows 11 effect)
- 🛒 **Live shop stock** — full catalog of seeds, gear and crates with rarity colors; in-stock items float to the top, synced to the game's 5-minute restock clock
- 🌦 **Live weather & moons** — current event with start time and countdown, plus the next upcoming moon
- 🔔 **Pick your own alerts** — click the bell on any item, weather or moon; a pleasant 3-note chime plays once per event (drop an `alert.wav` next to the app to use your own sound)
- 🌙 **Moon pre-alerts** — watched moons ring 60 seconds *before* they start
- 🧠 **Self-learning** — new items or weather types the API introduces are added and remembered automatically
- 🪶 **Feather-light** — pure Python standard library, no dependencies, ~50 MB RAM, ~0% CPU idle, polite API usage (one stock call per restock)

## Download

Grab the latest `.exe` from [Releases](../../releases) — no Python needed. Windows SmartScreen may warn because the binary is unsigned; the full source is right here if you want to verify or build it yourself.

## Run from source

Requires Python 3.9+ on Windows (tkinter included, no pip installs):

```
python stock_gui.py
```

Or double-click `GAG2 Stock.pyw` to run it without a console window.

## Build the exe yourself

```
pip install pyinstaller
pyinstaller --noconsole --onefile --name "GAG2-Stock-Watcher" --icon assets/icon.ico stock_gui.py
```

## Configuration

Everything lives next to the app:

| File | Purpose |
|---|---|
| `watchlist.json` | Your bell selections + learned items (auto-created) |
| `alert.wav` | Optional custom alert sound (overrides the built-in chime) |

## Security by design

The API response is treated as untrusted input: HTTPS only to `api.gag2.gg`, redirects rejected, 512 KB response cap, JSON-only parsing (never executed), and every field is type-checked and sanitized before display. The app opens no ports, runs no commands, and writes nothing but its own `watchlist.json`.

## Disclaimer

This is an **unofficial fan tool**. It is not affiliated with, endorsed by, or sponsored by gag2.gg, Roblox Corporation, or the creators of Grow A Garden 2. All game names and data belong to their respective owners. Data is fetched live from the public gag2.gg APIs on each user's machine — nothing is redistributed.

## License

[MIT](LICENSE) — made by **Maxmad7211**
