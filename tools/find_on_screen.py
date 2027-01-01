"""Prints the middle of the element with the given text in a uiautomator dump read from stdin."""

import re
import sys
from xml.etree import ElementTree

for node in ElementTree.fromstring(sys.stdin.read().strip()).iter("node"):
    if sys.argv[1].lower() in (node.get("text", "").lower(), node.get("content-desc", "").lower()):
        left, top, right, bottom = map(int, re.findall(r"\d+", node.get("bounds", "")))
        print((left + right) // 2, (top + bottom) // 2)
        break
else:
    sys.exit(f"{sys.argv[1]!r} is not on the screen")
