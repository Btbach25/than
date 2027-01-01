#!/usr/bin/env bash
# Tries the Android app on a running emulator, paired with tools/phone_demo.py on this computer.
# Needs adb, and the two APKs built with: gradle -p android assembleDebug assembleDebugAndroidTest
set -euo pipefail
trap 'echo "Failed at line $LINENO: $BASH_COMMAND"' ERR
cd "$(dirname "$0")/.."
app=io.github.btbach25.than
apks=android/app/build/outputs/apk
shots=dist/android; demo=dist/demo-pc
rm -rf "$shots" "$demo"; mkdir -p "$shots"

python tools/phone_demo.py "$demo" & pc=$!
trap 'kill $pc' EXIT
for _ in $(seq 50); do [ -s "$demo/link.txt" ] && break; sleep 0.2; done
link=$(cat "$demo/link.txt")

shot() { adb exec-out screencap -p > "$shots/$1.png"; }
adb logcat -c
adb install -r -g "$apks/debug/app-debug.apk"
adb install -r -g "$apks/androidTest/debug/app-debug-androidTest.apk"
adb shell appops set $app SYSTEM_ALERT_WINDOW allow

result=$(adb shell am instrument -w -e link "'$link'" $app.test/androidx.test.runner.AndroidJUnitRunner)
echo "$result"
grep -q "^OK (" <<< "$result"
for name in $(adb shell run-as $app ls files/shots | tr -d '\r'); do
    adb exec-out run-as $app cat "files/shots/$name" > "$shots/$name"
done

# The same by hand: open it, pair through the link, turn everything on.
adb shell am start -W -n $app/.ui.MainActivity; sleep 3; shot app-unpaired
adb shell am start -W -a android.intent.action.VIEW -d "'$link'" $app; sleep 2; shot app-pair
has() { # words, then what to ask the phone
    local words=$1; shift
    local answer; answer=$(adb shell "$@")
    grep -qF -- "$words" <<< "$answer"
}
tap() { # by the text on the screen
    adb shell uiautomator dump /sdcard/ui.xml > /dev/null
    adb shell cat /sdcard/ui.xml | python tools/find_on_screen.py "$1" > "$demo/tap" && adb shell input tap $(cat "$demo/tap")
}
tap Pair; sleep 5; shot app-paired
adb shell input swipe 400 1500 400 700 300; sleep 2
tap "Tell me about Claude"; sleep 2; shot app-switches
adb shell input swipe 400 1700 400 300 300; sleep 2

# A real widget on the home screen. Only the launcher's own words differ between versions.
tap "Add the widget to the home screen"; sleep 3; shot widget-ask
tap "Add automatically" 2>/dev/null || tap "Add to home screen"; sleep 3
adb shell input keyevent KEYCODE_HOME; sleep 3; shot widget-home
has "widget.MediumWidget" dumpsys appwidget
adb shell am start -W -n $app/.ui.MainActivity; sleep 2

tap "Let Than walk over other apps"; sleep 2; shot app-bottom
adb shell input keyevent KEYCODE_HOME; sleep 3; shot home

touch "$demo/working"; sleep 5; shot claude-chip
adb shell cmd statusbar expand-notifications; sleep 2; shot claude-working
has "Claude is working" dumpsys notification --noredact
touch "$demo/done"; sleep 5; shot claude-done
has "Claude is done" dumpsys notification --noredact
adb shell cmd statusbar collapse; sleep 1

# Turned sideways Than makes room, and comes back afterwards.
on_screen() {
    local windows; windows=$(adb shell dumpsys window windows)
    awk '/Window #/ {mine = / Than}/} mine && /isVisible=true/ {found = 1} END {exit !found}' <<< "$windows"
}
adb shell settings put system accelerometer_rotation 0
on_screen
adb shell am start -W -n $app/.ui.MainActivity; adb shell settings put system user_rotation 1; sleep 4; shot landscape
if on_screen; then echo "Than is in the way in landscape"; exit 1; fi
adb shell settings put system user_rotation 0; sleep 4
on_screen

# Everything survives a restart.
adb reboot; adb wait-for-device
until [ "$(adb shell getprop sys.boot_completed | tr -d '\r')" = 1 ]; do sleep 2; done
sleep 30; adb shell input keyevent KEYCODE_MENU; adb shell wm dismiss-keyguard; sleep 10; shot after-restart
on_screen
has "widget.MediumWidget" dumpsys appwidget

if adb logcat -d -b crash | grep -q "$app"; then adb logcat -d -b crash; exit 1; fi
echo "All good"
