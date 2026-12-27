#!/bin/bash
# The builder reads a local CrossOver release without bundling its contents.
exec python3 "$(dirname "$0")/build_package.py" "$@"
