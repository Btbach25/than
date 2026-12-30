#!/bin/bash
# Double-click this on a Mac. The work is done by scripts/uninstall.sh.
exec /bin/bash "$(dirname "$0")/scripts/uninstall.sh" "$@"
