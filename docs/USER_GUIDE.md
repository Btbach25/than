# User guide

- [Install, update, remove](#install-update-remove)
- [On a Mac](#on-a-mac)
- [Everyday use](#everyday-use)
- [What Than's moods mean](#what-thans-moods-mean)
- [Stats panel](#stats-panel)
- [Settings](#settings)
- [Growing up](#growing-up)
- [Crash log](#crash-log)
- [Claude Code](#claude-code)
- [Where files are kept](#where-files-are-kept)
- [Troubleshooting](#troubleshooting)

## Install, update, remove

**Install.** Download [than.zip](../../../releases/latest/download/than.zip), extract the whole folder, then double-click `install.bat`. It needs Windows 10 or 11 and an internet connection.

The installer works in three steps and shows its progress:

1. It creates a private Python environment in `%LOCALAPPDATA%\Programs\Than`. If Python 3.11 or newer is missing, it asks before installing it through winget.
2. It downloads the libraries Than uses (Qt, psutil and NVIDIA's NVML bindings), about 100 MB the first time.
3. It creates shortcuts on the Desktop and in the Start Menu, then opens Than.

It doesn't ask for Administrator rights. Afterwards you can delete the extracted folder.

**Update.** Quit Than, download the new zip, and run its `install.bat`. Settings, history and hours together are kept.

**Remove.** Run `uninstall.bat` from the zip. It removes the program, the shortcuts, the startup entry and the Claude Code hooks. Your data stays in `%LOCALAPPDATA%\Than`; delete that folder too if you don't need it.

## On a Mac

This is a trial version for macOS 14 or newer.

**Install.** Download [than-mac.zip](../../../releases/latest/download/than-mac.zip), extract it and drag **Than** to Applications. macOS blocks it the first time because it isn't signed by an Apple developer: try to open it once, then go to **System Settings, Privacy & Security**, scroll down and press **Open Anyway**. It needs a Mac with an Apple chip.

**Update.** Quit Than and replace the app with the new one.

**Remove.** In Settings, untick **Link with Claude** and **Start at login**, and save. Then quit Than and move it to the Trash.

**What's different**

- macOS has no official way to read the temperature in °C. The stats panel shows its four heat levels instead: Normal, Fair, Serious and Critical. There is no GPU load.
- Than stands above the Dock, and its icon is in the menu bar.
- If the icon is missing, open **System Settings, Menu Bar** and switch Than on under **Allow in the Menu Bar**. A right-click on the dragon opens the same menu.
- Data is kept in `~/Library/Application Support/Than`.
- On a MacBook with a notch, a full-screen app may not be noticed, so Than doesn't fade there.

## On an Android phone

Needs Android 9 or newer. The app works on its own, and shows your PC and Claude once paired.

**Install:** download `than.apk` to the phone and open it. Android asks once to allow installing from your browser or file app. Samsung's **Auto Blocker** (Settings, Security and privacy) refuses such files while it is on. With a cable and USB debugging, `adb install than.apk` works too. A test build may refuse to install over another one: uninstall the old one first.

**Pair:** turn sharing on under [Phone](#phone) on the PC, then tap **Pair with a PC** and scan the code. Without Google Play services, scan it with the camera app or paste the link.

**Widgets:** tap **Add the widget to the home screen**, or hold an empty spot on the home screen and choose Widgets, Than. The small one shows Than, battery and temperature. The wide one adds memory, storage, the PC and Claude.

There are ten looks: Meadow, Handheld, Arena, Night city, Inventory, Sea, Desk, Forge, Spaceship and Dark glass. Choose one for all widgets in the app, or **tap Than on a widget** for the next one on that widget only. Scroll the numbers to see more, or use the Phone, PC and Claude buttons on Handheld and Night city. Tap anywhere else to open the app.

**On a Samsung lock screen:** hold the lock screen, tap the row of widgets under the clock and choose Than. The one-cell size shows Than and Claude's 5-hour limit, the two-cell size adds what Than is up to and the week. Without a PC it shows battery and memory. It takes the colour of the clock. Samsung has no official way for other apps to do this, so it depends on the One UI version. If Than isn't in the list, restart the phone once. If it still isn't there, Samsung's free **Good Lock** app can do it: install its **LockStar** module, hold the lock screen, and tap **LockStar**, **App Widgets**. That way the home screen widgets work there as well. Anyone who picks up the phone can read it.

Than's mood follows the phone:

| It shows | When |
|---|---|
| Overheating | The battery reaches 45 °C, or Android reports severe heat |
| Battery is low | 15% or less, not plugged in |
| Getting warm | 40 °C |
| Memory or storage is full | Android runs out of memory, or less than 5% storage is free |
| Claude is working, Claude needs you | The PC says so |
| Charging, sleeping | Plugged in, or between 23:00 and 6:00 |

Widgets refresh every 15 minutes, the most Android allows, and right away while **Tell me about Claude** is on. Old PC numbers carry their time.

**Tell me about Claude:** a notification when Claude is done or needs you. While Claude works, Android 16 can show it as a live update in the status bar. On Samsung phones that depends on the One UI version. The app keeps one connection to the PC open for this, which costs some battery. If news comes late, set Than's battery use to **Unrestricted** (Settings, Apps, Than, Battery).

**Let Than out over other apps:** Android asks you to allow Than to appear on top. If that switch is greyed out, open Settings, Apps, Than, the three dots, and choose **Allow restricted settings** first. At the bottom Than walks, rests, does tricks and hunts. Now and then it takes off, and then mostly hovers in one place with tricks of its own. Up there it hunts ducks, dragonflies and bats, or sleeps hanging from the top edge. Tap to pet it, hold it to open the app, or drag it: let go near the bottom and it lands, let go higher up and it flies. It covers what is under it, so drag it away, or choose **Put away** in its notification. With **Stay there** in the notification, or **Stay in one place** in the app, it stays where you put it, on the floor or in the air, and only does tricks on the spot. It hides in landscape.

After a restart, whatever you turned on starts again by itself.

## Everyday use

| Do this | To get this |
|---|---|
| Click | Pet Than |
| Double-click | Open the stats |
| Hold and drag | Carry it; it drops back onto the taskbar |
| Scroll on it, or drag with the right button | Turn it around; tricks still play at their proper angle, and it faces you again after a few seconds |
| Right-click, or right-click the tray icon | Open the menu |

The menu has **Hide Than**, **PC stats**, **Settings**, **Phone**, **Weekly report**, **Crash log**, **Feed Than**, **Collection**, **Add an expense**, **Expenses**, **Stay in place**, **Do not disturb** and **Quit**.

When the PC is fine, Than looks at you, wags its tail and blinks. Every 18 to 40 seconds it does one of its 42 tricks, takes a stroll, or hunts a chicken, a rabbit or a crab.

Tick **Stay in place** to keep it where it stands. It then only does tricks on the spot: no strolls, hunts or skateboarding. You can still drag it elsewhere.

**Hidden Than and can't find the icon?** Open Than again, from the shortcut or the app. The one already running comes back and waves.

In full-screen apps Than fades and clicks pass through it. It then only speaks up about overheating or a low battery.

## What Than's moods mean

| Mood | When | How long |
|---|---|---|
| Too hot, breathing fire | Graphics card at 83 °C or more for 30 seconds | Until it cools down |
| Low battery, lying flat | 15% or less without a charger | Until plugged in |
| The PC cut out, dizzy | The PC shut down without warning last time | Until you pet it or open the stats |
| RAM nearly full | 88% or more | 8 seconds, again after 10 minutes |
| Disk nearly full | Less than 10% free | 8 seconds, again after 10 minutes |
| Offline | No network for 10 seconds | 8 seconds, again after 10 minutes |
| Getting warm | Graphics card at 72 °C or more for 10 seconds | 8 seconds, again after 10 minutes |
| Charging | The charger was just plugged in | 8 seconds |
| Working hard | CPU at 70% or more for 5 seconds | 8 seconds |
| Asleep | No keyboard or mouse for 5 minutes | Until you're back |

These are the defaults. The limits can be changed in Settings.

## Stats panel

Double-click Than to open it, and click anywhere else to close it. It has three tabs:

- **Overview:** GPU temperature and load, CPU load, RAM, battery, free disk space and network.
- **Claude:** how much of the 5-hour session and the week is used, and the tokens. See [Claude Code](#claude-code).
- **Apps:** the 7 heaviest apps by RAM or CPU.

GPU readings need an NVIDIA card. On battery they pause so the card can sleep.

![Six of the panel's looks, in its three layouts](images/panel.png)

**Looks:** press **Look** to choose one of ten pixel scenes or the plain one, and how it's laid out:

- **Scene on top:** Than stands in a strip above the numbers.
- **Full scene:** the scene fills the window and Than stands at the bottom.
- **Wide, like the widget:** a big Than on the left, the numbers on the right.

Clicking Than in the panel moves on to the next look. The looks are those of the phone's widgets, but the PC and the phone each keep their own choice.

## Settings

- **Warnings:** the limits in the table above.
- **Behaviour:** when Than naps, how often it repeats a warning, how often it checks the PC, whether it walks and hunts, and whether it starts with Windows.
- **Display:** Than's size and look.
- **Claude and Codex:** the link with Claude, and the token count.

Nothing changes until you press **Save**.

## Growing up

Than grows with the hours you spend at the PC together. Hours when you're away or the graphics card is overheating don't count.

| Level | Look | Hours together |
|---|---|---|
| 1 | Baby | 0 |
| 2 | Teen | 10 |
| 3 | Adult | 50 |

Under **Settings, Look** you can go back to any form you've unlocked. **Newest** always follows the current level. The evolution itself always plays from Than's real level.

## Crash log

Every time the PC cuts out or Than crashes, an entry is saved with the time, the last temperature, the peak of the 10 minutes before, RAM and battery. Open it from the menu. Than can say when it happened, not why. A temperature near the limit is a hint about heat, and a normal one points elsewhere, for example to power or a driver.

If there were measurements, the entry also has a chart of the last 10 minutes, and says how many screens were in use and whether that had just changed. The right edge of the chart is the moment the PC cut out.

## Weekly report

Right-click Than and choose **Weekly report** for the last 7 days: hours the PC was on, how often it got too hot, the highest GPU temperature, average RAM, the app that used the most RAM, and how often the PC cut out. Than mentions it once at the start of a new week.

To know the heaviest app, Than notes the name of the app using the most RAM every 5 minutes, except in full-screen apps or while you're away. The names stay on your computer and are deleted with the other measurements.

## Care points and snacks

You earn 1 care point for every hour at a PC without trouble, and 3 for fixing something that lasted over half a minute: cooling it down, freeing RAM or disk space, or plugging in a nearly empty battery. The same trouble pays at most once an hour. Points never go down by themselves.

Spend them under **Feed Than**. Each point also counts as 10 minutes together, so a fed Than grows up sooner. **Collection** shows everything Than can do, and you can replay what you've seen.

## Reminders

Off until you tick them in Settings:

- **Drink water:** after an hour at the PC, or the time you set. Five minutes away starts the count again.
- **Bedtime:** once a night, from the time you set until three hours later.

Both wait until you leave a full-screen app.

## Expenses

Choose **Add an expense** and type what and how much, then press Enter. On Windows you can also turn on a shortcut, Ctrl+Alt+M, in Settings.

| You type | Saved as |
|---|---|
| `coffee 35k` | 35,000 |
| `rent 3.5tr` or `điện 1tr2` | 3,500,000 and 1,200,000 |
| `pho 45.000` | 45,000 |
| `taxi 52k #work` | 52,000 in your own category, work |

Than guesses the category from the words, in English or Vietnamese. **Expenses** shows a month, lets you delete entries and saves everything as CSV. They stay in `expenses.db` on your computer and are never deleted by themselves.

## Phone

Choose **Phone** in the menu, tick **Share with my phone** and scan the code with the Than app for Android. If Windows asks about the firewall, allow private networks. The phone then shows your PC's and Claude's numbers and tells you when Claude is done.

Installing the app and what it can do are described in [On an Android phone](#on-an-android-phone).

- Both must be on the same Wi-Fi. Away from home the phone shows the last numbers and their time.
- The code is the key. Anyone who scans it can read these numbers on your network, so don't share a picture of it. **Unpair all phones** makes a new one.
- The phone gets numbers, moods and Than's own lines. It never gets app names, files, chats or expenses.

## Claude Code

Tick **Link with Claude** in Settings and open a new Claude Code session.

- Than forges iron while Claude works, and holds up a sign when Claude is done or needs you. It does no tricks, strolls or hunts meanwhile. Answers quicker than 20 seconds aren't announced.
- **Chats in the Claude desktop app** have no hooks, so linking also adds a small tool called `notify` to the app's `claude_desktop_config.json`. Quit the app completely before linking (also from the system tray), because a running app can overwrite its config. Then open it again and allow the tool when it first asks. Claude chooses when to call it. If it often forgets, add this to your personal preferences in the app: *When a longer task is done or you need my answer, call Than's notify tool.*
- The stats panel shows your weekly and 5-hour limits. Than asks Claude Code itself by running its `/usage` command: when you open the Claude tab, and every 10 minutes unless you're gaming or away. This uses no tokens. You need Claude Code on this computer, signed in with a Pro plan or higher. The copy inside the VS Code extension or the Claude desktop app counts too. It works wherever you use Claude, because the limits belong to your account.
- If there are no numbers, the Claude tab says why: Claude Code is missing, too old, or not signed in.
- If you already have your own status line, Than leaves it alone.
- **Count tokens** shows tokens for the running 5-hour session, today and the last 7 days, including today, from the logs that Claude Code and Codex keep on this computer. It works wherever you run them, also inside apps like Synara. Hover over a number to see input, cached input and output. Cached input is usually by far the largest part. The session is estimated from when replies came in.
- Codex writes its limits in those logs, so its weekly and 5-hour percentages appear as well. For Claude's percentages, tick **Link with Claude**.
- Than never asks for or reads your Claude login. `settings.json` and the app's config are backed up before they're changed.

## Where files are kept

Everything is in `%LOCALAPPDATA%\Than`:

| File | Content |
|---|---|
| `config.json` | Settings |
| `growth.json` | Hours together and level |
| `history.db` | Measurements of the last 30 days |
| `care.json` | Care points and the collection |
| `expenses.db` | Your expenses |
| `phone.json` | The key shared with your phone |
| `incidents.jsonl` | The latest 200 crashes |
| `session.json` | The heartbeat used to notice sudden shutdowns |
| `than.log` | Errors, for bug reports |

## Troubleshooting

**Windows warns about `install.bat`.** It does that for files from the internet that aren't signed. The file only starts `scripts\install.ps1`, which you can open in Notepad and read first.

**The install stops at step 2.** Check the internet connection and run `install.bat` again. A failed download is safe to repeat.

**Than isn't on the screen.** Look for its icon in the tray, also behind the small arrow, and choose **Show Than**.

**GPU temperature says "Not available".** Than reads NVIDIA cards only, and pauses on battery.

**Why is there no CPU temperature?** Reading it takes a kernel driver that some anti-cheat software blocks.

**Something else.** Open an issue as described in [Contributing](../CONTRIBUTING.md).
