#!/bin/bash
# fan_get_power.sh - показать максимальную мощность вентилятора (10-100%).
#
# Выводит одно число (проценты) - удобно для скриптов.
# Работает при запущенном GUI (через сокет) и без него (напрямую в Arduino).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ $# -eq 1 ] && { [ "$1" = "-h" ] || [ "$1" = "--help" ]; }; then
    echo "Использование: $(basename "$0")"
    echo "Выводит текущую максимальную мощность вентилятора (число, %)."
    exit 0
fi

if [ $# -ne 0 ]; then
    echo "Использование: $(basename "$0")" >&2
    exit 2
fi

exec python3 "$SCRIPT_DIR/gui_control.py" --get-max
