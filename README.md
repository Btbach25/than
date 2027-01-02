# Than

A voxel dragon that lives on your taskbar and keeps an eye on your PC. When the graphics card overheats it breathes fire, when RAM fills up it looks stuffed, and when the battery runs low it goes flat.

**[Meet Than](https://btbach25.github.io/than/)**, **[download for Windows](../../releases/latest/download/than.zip)** or **[for Mac](../../releases/latest/download/than-mac.zip)**, or read the [user guide](docs/USER_GUIDE.md).

![Than reacting to the PC](docs/images/states.gif)

## What it does

- **Watches your PC:** graphics card, RAM, battery, disk, network and CPU load. When something happens it changes its act, says a line, then goes back to normal.
- **Shows the numbers:** double-click it for a stats panel with three tabs: your PC, Claude, and the apps using the most RAM or CPU. It comes in ten pixel looks and three layouts.
- **Remembers sudden shutdowns:** after a crash it's dizzy and tells you when the PC cut out.
- **Keeps a crash log:** every PC or app crash is saved with a chart of the 10 minutes before it.
- **Sums up your week:** hours, heat, crashes and the app that used the most RAM.
- **Links with Claude Code (optional):** it forges iron while Claude works, holds up a sign when Claude is done or needs you, and shows your weekly limit in the stats panel.
- **Knows when to be quiet:** in full-screen apps it fades and lets clicks through, and only speaks up about overheating or a dying battery.
- **Entertains itself:** 42 idle tricks, from juggling to skateboarding, plus strolls and hunting trips. Tick **Stay in place** in its menu to keep it on one spot.
- **Looks after you too:** optional reminders to drink water and go to bed, care points to buy it snacks, and a one-line expense log (`coffee 35k`).
- **Comes along on your phone (optional):** an [Android app](docs/USER_GUIDE.md#on-an-android-phone) with home screen widgets, news when Claude is done, and a Than that walks and flies over your other apps.
- **Grows up:** 10 hours together unlock its teenage form and 50 hours the adult one. You can go back to an earlier look in Settings.

![Some of its idle tricks](docs/images/idle.gif)

![Than hunting a rabbit](docs/images/hunt.gif)

![Six looks of the stats panel](docs/images/panel.png)

## Install

You need Windows 10 or 11.

1. Download [than.zip](../../releases/latest/download/than.zip) and extract the whole folder.
2. Double-click `install.bat`. If Python 3.11 or newer is missing, it offers to install it.
3. From then on, open Than from the Desktop or the Start Menu.

**On a Mac (trial, Apple chips):** download [than-mac.zip](../../releases/latest/download/than-mac.zip), extract it and drag **Than** to Applications. How to open it the first time and what differs are listed in the [user guide](docs/USER_GUIDE.md#on-a-mac).

Run `install.bat` from a newer version to update, and `uninstall.bat` to remove it. Windows may ask before running a file from the internet. Both files only call the scripts in the `scripts` folder, which you can open and read.

| Do this | To get this |
|---|---|
| Click | Pet it |
| Double-click | Open the stats |
| Hold and drag | Carry it somewhere else |
| Scroll on it, or drag with the right button | Turn it around |
| Right-click | Open the menu: stay in place, mute, settings, hide, quit |

## On your phone

![The Android app, its widgets and a notification](docs/images/android.png)

![The ten widget looks](docs/images/widgets.png)

The Android app shows your phone, your PC and Claude. It talks to the PC over your own Wi-Fi, encrypted. Install the app, then scan the code under **Phone** in Than's menu. The [user guide](docs/USER_GUIDE.md#on-an-android-phone) has the details.

## Link with Claude

![Than while Claude works, finishes, waits and runs out of usage](docs/images/claude.gif)

Quit the Claude desktop app if you use it. In Settings, tick **Link with Claude**, then open a new Claude Code session or the app. Than adds a few hooks and a status line to `~/.claude/settings.json` after making a backup. Untick it to remove them all.

- You get news wherever Claude Code runs hooks on your PC.
- Chats in the Claude desktop app have no hooks. If the app is installed, linking also adds a `notify` tool to it: Claude calls it when a longer reply is done or needs you. Allow the tool the first time it asks. Claude decides when to call it, so some replies go unannounced.
- Chats on claude.ai in a browser aren't covered.
- The Claude tab shows how much of the 5-hour session and the week is used. Than asks your own Claude Code with its `/usage` command, which uses no tokens. You need Claude Code signed in with a Pro plan or higher.
- Than never asks for or reads your Claude login.

## Count tokens

In Settings, tick **Count tokens**. The stats panel then shows tokens for this 5-hour session, today and the last 7 days for Claude Code and Codex, wherever you run them: a terminal, an editor or an app such as Synara. If you use Codex, its weekly and 5-hour limits appear too.

The numbers come from the logs both tools keep on your computer, so other computers and chats on claude.ai aren't included.

This is an independent project, not made or endorsed by Anthropic.

## Privacy

Than itself sends nothing over the internet, and nothing at all unless you pair your phone. The phone gets numbers only, encrypted, on your own network. If you link it with Claude, it runs your own Claude Code to ask for your limits, and Claude Code contacts Anthropic as it always does. Measurements stay in `%LOCALAPPDATA%\Than` and are deleted after 30 days; the crash log keeps the latest 200 entries. When linked with Claude Code, it stores only event types and usage percentages, never chat text. Counting tokens is off until you turn it on. It opens the logs of Claude Code and Codex, which also hold your chats, but keeps only the numbers. Than doesn't log keys, take screenshots, read window titles, touch other processes or need Administrator rights.

## Limits

- No CPU temperature. Reading it takes a kernel driver, which some anti-cheat software blocks.
- Graphics card temperature works on NVIDIA only, and pauses on battery so the card can sleep.
- Than can tell when the PC cut out, not why.

## Contributing

Bug reports and ideas are welcome in Issues. Only the owner pushes to this repository; [Contributing](CONTRIBUTING.md) explains how to run the code, test it and suggest a change.

[Architecture](docs/ARCHITECTURE.md) explains the layers and the mood rules. [Test cases](docs/TEST_CASES.md) lists what is tested automatically and what has to be tried by hand. [Changelog](CHANGELOG.md) lists what is new in each version.

The art is drawn by code. Edit `tools/dragon.js`, then run `python tools/build_sprites.py` (needs Node.js) to rebuild all of it.

## License

Code under [MIT](LICENSE). Art and character under [CC BY 4.0](than/assets/LICENSE.md).
