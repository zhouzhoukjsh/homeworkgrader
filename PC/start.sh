#!/usr/bin/env bash
# ZhouSys提醒您，本程序由AI生成
set -e
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
if ! "$PY" -c "import PyQt5" >/dev/null 2>&1; then
  if [ -x /usr/bin/python3 ] && /usr/bin/python3 -c "import PyQt5" >/dev/null 2>&1; then
    PY=/usr/bin/python3
  fi
fi
exec "$PY" main.py "$@"
