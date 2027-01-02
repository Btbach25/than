"""What Than says."""

from __future__ import annotations

import random
import sys

from than.core.types import Mood

# Than stays quiet for moods that aren't listed here.
LINES: dict[Mood, tuple[str, ...]] = {
    Mood.CRASHED: (
        "Your PC cut out earlier. Check your open files.",
        "Whoa, did we crash? Better check your unsaved work.",
        "That shutdown scared me! Is the power cable okay?",
    ),
    Mood.HOT: (
        "Your graphics card is roasting! Lift the laptop up a bit.",
        "The graphics card is stealing my fire job. Give it air!",
        "So hot! Close something and let the graphics card rest.",
        "The graphics card is hotter than my fire. Raise the PC!",
    ),
    Mood.LOW_BATTERY: (
        "Battery's almost empty. Plug me in!",
        "I'm fading with the battery. Where's the charger?",
        "Very low battery. Save your work and plug in.",
    ),
    Mood.RAM_FULL: (
        "RAM is packed. Maybe close a few tabs?",
        "How many tabs is that? I can't breathe!",
        "RAM is nearly full. Close an app you're not using.",
        "Double-click me to see who's eating the RAM.",
    ),
    Mood.DISK_FULL: (
        "The disk is nearly full. Empty the Recycle Bin?",
        "Running out of space. Clean up your downloads?",
        "No room left to hide my treasure!",
    ),
    Mood.NO_NETWORK: (
        "We're offline. Check the Wi-Fi?",
        "The internet wandered off. Try restarting the router.",
        "No network! Is the cable still plugged in?",
    ),
    Mood.WARM: (
        "The graphics card is getting warm.",
        "Bit warm. Don't leave the laptop on the bed.",
        "Warming up. Keep the air vents clear.",
    ),
    Mood.COOLED: (
        "Phew, the GPU cooled down. Thanks!",
        "Much better. I can breathe again.",
        "Nice and cool. Carry on!",
    ),
    Mood.CHARGING: (
        "Power's back. Delicious!",
        "Nom nom, tasty electricity.",
        "Charging! I'm stealing a bite.",
    ),
}

WATER_LINES = (
    "Water break! Your keyboard can wait.",
    "Time for a glass of water. I'll keep watch.",
    "You've been at it for a while. Drink something!",
)
BED_LINES = (
    "It's bedtime. Save your work and go to sleep.",
    "Yawn. Shall we call it a day?",
    "Late enough! The PC needs rest, and so do you.",
)
FED_LINES = ("Yum!", "Delicious, thank you!", "More of that, please!", "Nom nom nom.")
FIXED_LINES = {
    "heat": "You cooled us down! 3 care points.",
    "ram": "So much room! 3 care points.",
    "disk": "Lovely and tidy. 3 care points.",
    "battery": "Saved in time! 3 care points.",
}
COLLECTION_DONE = "You've seen everything I can do!"

# The last run was cut off but the PC wasn't: don't blame the PC.
APP_CRASH_LINES: tuple[str, ...] = (
    "I got cut off earlier, but I'm back!",
    "Hey, who switched me off? I'm back now.",
    "I fainted for a moment. All better now.",
)

MOOD_TEXTS: dict[Mood, str] = {
    Mood.CRASHED: "The PC cut out",
    Mood.HOT: "Too hot",
    Mood.LOW_BATTERY: "Low battery",
    Mood.RAM_FULL: "RAM nearly full",
    Mood.DISK_FULL: "Disk nearly full",
    Mood.NO_NETWORK: "Offline",
    Mood.WARM: "Getting warm",
    Mood.COOLED: "Cooling down",
    Mood.GAMING: "Game time",
    Mood.MUTED: "Do not disturb",
    Mood.CHARGING: "Charging",
    Mood.BUSY: "Working hard",
    Mood.SLEEPING: "Asleep",
    Mood.IDLE: "Feeling great",
}

MAC_WORDS = {"graphics card": "Mac", "GPU": "Mac", "Recycle Bin": "Trash", "laptop": "Mac", "PC": "Mac"}


def pick_line(mood: Mood, rng: random.Random, *, app_crash: bool = False) -> str | None:
    """Pick a line for the mood, None if it needs no words.

    `app_crash` only matters for CRASHED: True when just the app died and the PC kept running.
    """
    lines = APP_CRASH_LINES if app_crash and mood is Mood.CRASHED else LINES.get(mood)
    return _for_this_computer(rng.choice(lines)) if lines else None


def mood_text(mood: Mood) -> str:
    """The short mood label for the stats panel."""
    return _for_this_computer(MOOD_TEXTS[mood])


def _for_this_computer(text: str) -> str:
    """A Mac reports heat for the whole computer, and names a few things differently."""
    if sys.platform != "darwin":
        return text
    for theirs, ours in MAC_WORDS.items():
        text = text.replace(theirs, ours)
    return text
