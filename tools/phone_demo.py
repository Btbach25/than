"""A PC for the Android emulator to pair with: the real server, made-up numbers.

    python tools/phone_demo.py demo-folder

Writes the pairing link to demo-folder/link.txt. Create demo-folder/working to make Claude start working, and
demo-folder/done to send the news that it is done.
"""

import sys
import time
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QTimer

from than.core.claude import ClaudeUsage, UsageWindow
from than.core.tokens import TokenReport, Tokens, ToolTokens
from than.core.types import Snapshot
from than.phone.protocol import pair_link
from than.phone.server import PhoneServer
from than.phone.status import build_status

HOST = "10.0.2.2"  # how the emulator sees the computer it runs on


def main(folder: Path) -> int:
    app = QCoreApplication([])
    folder.mkdir(parents=True, exist_ok=True)

    def status() -> dict:
        now = time.time()
        snap = Snapshot(ts=now, gpu_temp=61.0, gpu_percent=12.0, cpu_percent=18.0, ram_percent=70.0)
        usage = ClaudeUsage(now, UsageWindow(39, now + 2.2 * 86400), UsageWindow(35, now + 6600))
        tokens = TokenReport(claude=ToolTokens(Tokens(9e5), Tokens(2.75e7), Tokens(4e8)))
        state = "working" if (folder / "working").exists() else "idle"
        return build_status(now, snap, "idle", "Feeling great", 2, state, usage, tokens)

    server = PhoneServer(folder, status, "Demo PC")
    if not server.start():
        return 1

    def look() -> None:
        if (folder / "done").exists():
            (folder / "done").unlink()
            (folder / "working").unlink(missing_ok=True)
            server.tell("claudedone", "Claude's done. Go have a look!")
        server.refresh()

    timer = QTimer(interval=200)
    timer.timeout.connect(look)
    timer.start()
    (folder / "link.txt").write_text(pair_link(server._key, [HOST], server.port, "Demo PC"), encoding="utf-8")
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
