"""Starts the packaged Mac app. There is no separate Python in it, so it also answers for the small tools.

Claude calls `python -P -m than.claude.hook ...`. In the package the app itself stands in for `python`.
"""

import sys

HOOK, SERVER = "than.claude.hook", "than.claude.mcp"


def main() -> int:
    """Import only what's needed, because Claude waits for the hook and it doesn't need Qt."""
    args = sys.argv[1:]
    if args[:3] == ["-P", "-m", HOOK]:
        from than.claude import hook

        return hook.main(args[3:])
    if args[:3] == ["-P", "-m", SERVER]:
        from than.claude import mcp

        return mcp.main()
    from than import app

    return app.main()


if __name__ == "__main__":
    sys.exit(main())
