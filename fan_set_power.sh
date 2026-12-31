#!/bin/bash
# fan_set_power.sh - установить максимальную мощность вентилятора (10-100%).
#
# Использование:
#   ./fan_set_power.sh 60
#
# Работает при запущенном GUI (через сокет) и без него (напрямую в Arduino).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ $# -eq 1 ] && { [ "$1" = "-h" ] || [ "$1" = "--help" ]; }; then
    echo "Использование: $(basename "$0") <10-100>"
    echo "Устанавливает максимальную мощность вентилятора в процентах."
    exit 0
fi

if [ $# -ne 1 ]; then
    echo "Использование: $(basename "$0") <10-100>" >&2
    exit 2
fi

exec python3 "$SCRIPT_DIR/gui_control.py" --set-max "$1"
