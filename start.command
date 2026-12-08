#!/bin/bash
# Double-click to start JJ Match on a Mac. The first start installs what it needs.
cd "$(dirname "$0")" || exit 1
make install && exec .venv/bin/jetty-match serve --open --port "${PORT:-8000}"
