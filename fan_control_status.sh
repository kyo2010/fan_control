#!/bin/bash
# fan_control_status.sh - проверка: запущен ли Fan Control GUI и его параметры,
# включая скорость и мощность вентилятора; установка максимальной мощности.
#
# Использование:
#   ./fan_control_status.sh                  - показать состояние
#   ./fan_control_status.sh --set-max 60     - установить макс. мощность 60%
#   ./fan_control_status.sh --get-max        - показать макс. мощность числом
#
# Единственный источник параметров - GUI (Unix-сокет
# /tmp/fan_control_status.sock). Если GUI не запущен (или сокет недоступен) -
# все параметры N/A; Arduino напрямую не опрашивается (кроме --set-max /
# --get-max, которые работают и без запущенного GUI).

GUI_PATTERN='gui_contr[o]l'   # скобки - чтобы паттерн не ловил сам себя
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG="$SCRIPT_DIR/gui_control.json"
AUTOSTART="$HOME/.config/autostart/fan-control-gui.desktop"
SOCKET=/tmp/fan_control_status.sock

usage() {
    cat <<EOF
Использование: $(basename "$0") [--set-max N | --get-max | --help]

Без аргументов  - показать состояние Fan Control.
--set-max N    - установить максимальную мощность вентилятора (10-100%).
--get-max      - вывести текущую максимальную мощность (число).
--help         - эта справка.
EOF
}

case "${1:-}" in
    -h|--help)
        usage
        exit 0
        ;;
    --set-max)
        if [ $# -lt 2 ]; then
            echo "Ошибка: укажите значение 10-100: $0 --set-max 60" >&2
            exit 2
        fi
        exec python3 "$SCRIPT_DIR/gui_control.py" --set-max "$2"
        ;;
    --set-max=*)
        exec python3 "$SCRIPT_DIR/gui_control.py" --set-max "${1#*=}"
        ;;
    --get-max)
        exec python3 "$SCRIPT_DIR/gui_control.py" --get-max
        ;;
    '')
        ;;
    *)
        echo "Неизвестный аргумент: $1" >&2
        usage >&2
        exit 2
        ;;
esac

echo "=== Fan Control - состояние ==="

# 1. Процесс GUI
PID=$(pgrep -f "$GUI_PATTERN" | head -1)
if [ -n "$PID" ]; then
    echo "GUI:        ЗАПУЩЕН (PID $PID)"
    echo "            работает: $(ps -o etime= -p "$PID" | tr -d ' ')"
else
    echo "GUI:        не запущен"
fi

# 2. Tray-зависимости
python3 -c "import pystray, PIL" 2>/dev/null \
    && echo "Трей:       pystray+Pillow доступны" \
    || echo "Трей:       pystray/Pillow НЕТ (иконка не появится)"

# 3. Автозапуск при входе
if [ -f "$AUTOSTART" ]; then
    echo "Автозапуск:  включён"
else
    echo "Автозапуск:  выключен"
fi

# 4. Настройки GUI
if [ -f "$CONFIG" ]; then
    python3 - "$CONFIG" <<'PYEOF'
import json, sys
try:
    d = json.load(open(sys.argv[1]))
    print(f"Порт:         {d.get('last_port', '-')}")
except Exception as e:
    print(f"Настройки:    ошибка чтения ({e})")
PYEOF
fi

# 5. Скорость и мощность вентилятора (только из GUI по сокету)
echo "Вентилятор:"
if [ -n "$PID" ] && [ -S "$SOCKET" ]; then
    python3 - "$SOCKET" <<'PYEOF'
import socket, json, sys
try:
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(10)
    s.connect(sys.argv[1])
    s.sendall(b'STATUS\n')
    line = s.makefile('r').readline()
    s.close()
    d = json.loads(line)
    sp = d.get('speed_pct')
    rpm = d.get('rpm')
    fm = d.get('fan_max')
    out = [f"  Скорость:    {sp}%"]
    out.append(f"  RPM:         {rpm if rpm is not None else 'N/A'}")
    out.append(f"  Мощность:    макс {fm if fm is not None else 'N/A'}%")
    out.append(f"  Мониторинг GPU: {'вкл' if d.get('auto_mode') else 'выкл'}")
    out.append(f"  Связь:       {'OK' if d.get('connected') else 'НЕТ'}")
    if d.get('auto_mode'):
        gpu = d.get('gpu') or {}
        if gpu.get('available'):
            out.append(f"  GPU:         макс {gpu.get('max_temp')}°C "
                       f"(карт: {gpu.get('count', 1)})")
        else:
            out.append("  GPU:         N/A")
    print('\n'.join(out))
except Exception as e:
    print(f"  ошибка сокета: {e}")
    print("  Скорость:    N/A")
    print("  RPM:         N/A")
    print("  Мощность:    N/A")
    print("  Мониторинг GPU: N/A")
    print("  Связь:       N/A")
PYEOF
else
    # GUI не запущен или сокет недоступен - данные отсутствуют
    if [ -z "$PID" ]; then
        echo "  (GUI не запущен - данные недоступны)"
    else
        echo "  (GUI запущен, но сокет недоступен)"
    fi
    echo "  Скорость:    N/A"
    echo "  RPM:         N/A"
    echo "  Мощность:    N/A"
    echo "  Мониторинг GPU: N/A"
    echo "  Связь:       N/A"
fi
