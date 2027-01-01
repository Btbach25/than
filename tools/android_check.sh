#!/usr/bin/env bash
# Tries the Android app on a running emulator, paired with tools/phone_demo.py on this computer.
# Needs adb, and the two APKs built with: gradle -p android assembleDebug assembleDebugAndroidTest
set -euo pipefail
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
adb pull "/sdcard/Android/data/$app/files/shots/." "$shots"

# The same by hand: open it, pair through the link, turn everything on.
adb shell am start -W -n $app/.ui.MainActivity; sleep 3; shot app-unpaired
adb shell am start -W -a android.intent.action.VIEW -d "'$link'" $app; sleep 2; shot app-pair
tap() { # by the text on the screen
    adb shell uiautomator dump /sdcard/ui.xml > /dev/null
    adb shell cat /sdcard/ui.xml | python tools/find_on_screen.py "$1" | xargs adb shell input tap
}
tap Pair; sleep 5; shot app-paired
adb shell input swipe 400 1500 400 700 300; sleep 2
tap "Tell me about Claude"; sleep 2; shot app-switches
adb shell input swipe 400 1700 400 300 300; sleep 2
tap "Let Than walk over other apps"; sleep 2; shot app-bottom
adb shell input keyevent KEYCODE_HOME; sleep 3; shot home
adb shell dumpsys window windows | grep -q "Window{.* Than}"

touch "$demo/working"; sleep 5
adb shell cmd statusbar expand-notifications; sleep 2; shot claude-working
adb shell dumpsys notification --noredact | grep -q "Claude is working"
touch "$demo/done"; sleep 5; shot claude-done
adb shell dumpsys notification --noredact | grep -q "Claude is done"
adb shell cmd statusbar collapse

if adb logcat -d -b crash | grep -q "$app"; then adb logcat -d -b crash; exit 1; fi
echo "All good"
