# Architecture

```
Sampler ──Snapshot──▶ Brain ──Decision──▶ PetWindow
   │                    ▲                    │ click / drag
   └──▶ Store           └── Config ──────────┴──▶ StatsPanel, SettingsDialog, Tray
```

| Layer | Job | May import |
|---|---|---|
| `than/core` | Data types, settings, mood rules, growth | Standard library only |
| `than/monitor` | Reads the PC, writes SQLite, notices sudden shutdowns | `core`, psutil, pynvml, ctypes |
| `than/claude` | Claude Code hooks, file mailbox, edits Claude's `settings.json` | `core`, `monitor.winapi`, standard library |
| `than/ui` | Drawing and mouse | `core`, `monitor.incidents`, PySide6 |
| `than/macos.py` | Every macOS call. Safe values elsewhere | Standard library only |
| `than/worker.py` | Background thread that runs `monitor` | `core`, `monitor`, PySide6 |
| `than/diagnostics.py` | Catches unhandled errors and writes the log | PySide6 |
| `than/app.py` | Wires the layers together | Everything |

`core` doesn't know Qt exists, so it can be tested with a fake clock. `monitor` runs in its own thread, so a slow measurement never freezes the picture.

## Mood rules

Highest priority first, in the order `Mood` declares them, with three exceptions:

- `GAMING` while a full-screen app is open: only `HOT` and `LOW_BATTERY` may interrupt. `CRASHED` waits until the game closes.
- `MUTED` while the user asked for quiet: only `HOT` and `LOW_BATTERY` may interrupt, and other moods say nothing.
- `COOLED` shows for 5 seconds right after `HOT` ends, and ranks above `WARM` during that time.

**Brief news.** `RAM_FULL`, `DISK_FULL`, `NO_NETWORK`, `WARM`, `CHARGING` and `BUSY` show for 8 seconds, then Than goes back to normal even if the cause is still there. All but `CHARGING` and `BUSY` are shown again every `say_cooldown_s`. A charger that was already plugged in at startup isn't news.

Idle tricks play while the mood is `IDLE` or `CHARGING`.

To avoid flickering:

- `HOT` starts at `gpu_temp >= gpu_hot` for `hot_hold_s` seconds and ends at `gpu_temp < gpu_hot - 5`.
- `WARM` starts at `gpu_temp >= gpu_warm` for `warm_hold_s` seconds and ends at `gpu_temp < gpu_warm - 5`.
- `RAM_FULL` starts at `ram_full` and ends below `ram_full - 5`. `DISK_FULL` starts below `disk_low` and ends from `disk_low + 2`.
- `LOW_BATTERY` needs `battery_percent <= battery_low` without a charger. It ends when plugged in or above `battery_low + 2`.
- `NO_NETWORK` needs `net_ok is False` for 10 seconds. `BUSY` needs CPU `>= cpu_busy` for 5 seconds and ends below `cpu_busy - 10`.
- `CHARGING` means plugged in below 100%. `SLEEPING` means `idle_seconds >= idle_sleep_s`.
- A gap of more than 60 seconds between samples (the PC just woke up) restarts every countdown.
- A field that is `None` switches off the rules that use it.

Than speaks only when the mood has just changed, and at most once per mood every `say_cooldown_s`.

## Growing up

`Growth` counts the time the user is at the PC while it isn't overheating, and saves it in `growth.json`. At 10 and 50 hours Than is ready for the next level. The level only goes up once the evolution can be seen: Than visible, idle, and nothing full-screen.

The level and the look are separate. `Config.look` picks an unlocked form, or 0 for the newest. An evolution always plays from the real level, then Than returns to the picked look.

## Animation

- `tools/dragon.js` builds the dragon from voxels and draws each frame at its default angle, front-facing unless the action turns. The result is one PNG sheet per animation plus the raw voxels (`.vox`).
- The animations are written in beats, 10 a second, and shown at 20 frames a second. Every second frame mixes the poses around it, joint by joint.
- Most sheets end with a *lead*: 10 frames from the resting pose into the first frame, in which Than turns, moves its arms and takes out its things. Played backwards it's the way out. `PetWindow` and the Android `SpriteView` put the two together as a bridge between any two animations. Dragging, falling and the steps of a hunt follow at once, without one.
- The app shows the PNG sheets. Only while Than is turned does `Turntable` draw the voxels with QPainter, using the same projection and light, which are stored in `manifest.json`.
- The landing page in `site` uses the same sprites and voxels. `python tools/build_site.py` puts it together in `dist/site`, and `pages.yml` publishes it. The Android button only appears once the newest release has `than.apk`; the release workflow rebuilds the page for that.
- When an action starts at another angle, the body turns into it instead of jumping.
- `speed` in the manifest is in voxels per second. The window moves at exactly that speed, so planted feet don't slide.
- A hunt is a queue of scenes: `sneak_*`, `chase_*`, then `catch_*` or `miss_*`.
- Idle tricks repeat whole loops until at least 8 seconds have passed.

## When things break

- A broken sensor only turns its own field into `None`. Anything that slips through is written to `than.log` and the app carries on.
- `session.json` holds a heartbeat. If the last run didn't end cleanly, `SessionGuard` tells a dead PC from a dead app.
- Both kinds go into `incidents.jsonl` with the last sample and the highest temperature of the 10 minutes before. App crashes also get the traceback from `crash.log`. The latest 200 are kept.
- Opening Than twice doesn't start a second one. It leaves a file in `calls`, and the running Than shows itself. On a Mac, opening an open app only activates it, which does the same.
- If the data folder isn't writable, Than uses a temporary one.

## The Claude Code link

```
Claude Code ──hooks, status line──▶ than.claude.hook ──JSON files──▶ ClaudeInbox ──▶ ClaudeTracker ──▶ PetWindow
```

When the user turns it on, `connect()` adds five background hooks (`UserPromptSubmit`, `Stop`, `StopFailure`, `SessionEnd`, `Notification`) and a status line to Claude Code's `settings.json`. The original is backed up first, and an odd or corrupt file is left alone. An existing status line stays, in which case Than has no usage numbers. `disconnect()` removes only the entries marked `than.claude.hook`.

The Claude app's chat has no hooks. There, `connect()` also registers `than.claude.mcp`, a stdio MCP server with one tool, `notify`, in the app's `claude_desktop_config.json`. It posts to the same mailbox. It takes only `done` or `waiting`, so no chat text can reach Than. A chat never reports that it started, so its `done` is always announced, and there's no working animation.

```
Claude app ──notify tool──▶ than.claude.mcp ──JSON files──▶ ClaudeInbox
```

- The hook keeps only the event type, session id, time and usage percentages. Chat text is dropped inside the hook process.
- Usage comes from two places, and the newest wins: the `rate_limits` field Claude Code hands to status lines, and `UsageCheck`, which runs the user's own `claude -p /usage` and reads `usage_report` from the answer. That field is described in the types of Anthropic's Agent SDK. The command is answered without a model, so it costs no tokens, and it runs without tools, hooks, MCP servers or a saved session. Claude Code handles its own login.
- Than doesn't use Claude logins, tokens or private APIs: the [terms](https://code.claude.com/docs/en/legal-and-compliance) don't allow that for third-party software.

## Counting tokens

```
~/.claude/projects, ~/.codex/sessions ──new lines──▶ TokenCounter (worker thread) ──TokenReport──▶ StatsPanel
```

Off by default. `TokenCounter` remembers how far it read each `.jsonl` file and only reads what was added, for at most a quarter of a second at a time. It keeps times, message ids, token counts and Codex's limit percentages in memory, and writes nothing.

- Claude Code logs one reply several times, and again in resumed sessions, so replies are counted by message and request id.
- Codex logs a running summary, and in newer versions a record per request. A turn that has records ignores its summaries. A forked session starts with a copy of its parent, which is skipped.
- `CLAUDE_CONFIG_DIR` and `CODEX_HOME` are respected.

## Phone link

```
Android app ──TCP, AES-256-GCM──▶ PhoneServer ──build_status()──▶ numbers and moods
```

Off by default, and the only part that opens a port (47821, or a free one). `than/phone/protocol.py` describes the messages. The 32-byte key goes from screen to camera in a QR code and never over the network. Without it a visitor gets silence. Addresses outside private networks are refused.

- One connection, one question, one answer. The phone can ask the PC to hold the answer for up to 50 seconds until there is news, which costs less battery than asking often.
- The question holds a random value that the answer repeats, so an old answer can't be replayed.
- If the PC gets a new address, the phone calls out by UDP broadcast and only its own PC understands it.
- The server runs in the UI thread on Qt's sockets, which never block.

## Android app

`android` is a small Kotlin app with plain Android views. Its only library is Google's code scanner, which needs no camera permission.

| Package | Job |
|---|---|
| `link` | The protocol, the pairing and asking the PC |
| `core` | Moods, wording, and how Than walks and flies. No Android classes, so it's tested on the computer |
| `ui` | The screen and the small window Than lives in over other apps |
| `widget` | `Board` holds the numbers, each `Design` draws one look, and `Painter` turns both into the pictures a widget shows |
| `PetService` | Runs only while walking or news is turned on |
| `widget/LockPainter` | The white widget for Samsung's lock screen. What One UI needs to list it is in `res/values/samsung.xml` |
| `RefreshJob` | Refreshes the widgets every 15 minutes |

Than on the ground comes straight from `than/assets/sprites` at build time. The flying animations are only for the phone and live in `assets/air`. `tools/build_sprites.py` makes both: an animation either gets beating wings and dangling legs, or a cloud if it needs a floor.

Android widgets can only show simple views, so nearly everything in them is a picture. Only the list scrolls, and Than is four pictures that take turns. The pixel scenes and icons in `than/assets/looks/widget` are shared with the PC's stats panel (`than/ui/looks.py`) and can be edited with any pixel editor. `tests/shared/phone.json` is a message sealed by Python that both sides must read, so the two can't drift apart.

## Why there is no CPU temperature

Windows only lets kernel drivers read that sensor. The most common driver today (PawnIO) makes FACEIT refuse to run and needs Administrator rights, so Than relies on GPU temperature through NVML and on CPU load.

## What Than doesn't do

It doesn't read other processes' memory or inject code, log keys, take screenshots, need Administrator rights or send data anywhere. The network check only looks at the state of local adapters. Idle time comes from `GetLastInputInfo`, which returns a single timestamp.

At startup, if the last run didn't end cleanly, Than runs `wevtutil` to ask the Windows system log for an abnormal shutdown (event 41 or 6008). It reads no other events.
