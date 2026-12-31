#!/bin/bash

# Скрипт для прошивки Arduino с heartbeat системой

set -e

echo "========================================"
echo "Прошивка Arduino - Heartbeat система"
echo "========================================"
echo ""

PORT="/dev/ttyUSB0"
BOARD="arduino:avr:uno"
SKETCH="arduino_d9_control.ino"

# Проверка подключения Arduino
echo "1. Проверка подключения Arduino..."
if [ ! -e "$PORT" ]; then
    echo "❌ Ошибка: Arduino не найден на $PORT"
    echo "   Подключите Arduino и попробуйте снова"
    exit 1
fi
echo "✓ Arduino найден на $PORT"

# Компиляция скетча
echo ""
echo "2. Компиляция скетча..."
cd /home/kkv/prj/fan_control
arduino --verify --board $BOARD $SKETCH 2>&1 | grep -E "(Использует|Ошибка|error)" || true

if [ $? -ne 0 ]; then
    echo "⚠ Компиляция завершилась с предупреждениями, но продолжаем..."
fi

# Поиск скомпилированного HEX файла
echo ""
echo "3. Поиск скомпилированного файла..."
HEX_FILE=$(find /tmp -name "*.hex" -type f 2>/dev/null | grep arduino | sort -r | head -1)

if [ -z "$HEX_FILE" ]; then
    echo "❌ Ошибка: HEX файл не найден"
    exit 1
fi

echo "✓ Найден HEX файл: $HEX_FILE"
echo "  Размер: $(ls -lh $HEX_FILE | awk '{print $5}')"

# Прошивка Arduino
echo ""
echo "4. Прошивка Arduino..."
echo "   Порт: $PORT"
echo "   Скорость: 57600 бод"
echo ""

sudo avrdude -p m328p -c arduino -P $PORT -b 57600 -U flash:w:$HEX_FILE:i

if [ $? -eq 0 ]; then
    echo ""
    echo "========================================"
    echo "✓ ПРОШИВКА УСПЕШНО ЗАВЕРШЕНА!"
    echo "========================================"
    echo ""
    echo "Arduino теперь отправляет heartbeat каждые 1000мс"
    echo ""
    echo "Следующие шаги:"
    echo "1. Запустите GUI: python3 gui_control.py"
    echo "2. Выберите порт $PORT"
    echo "3. Нажмите 'Подключить'"
    echo "4. Внизу окна появится статус бар с heartbeat"
    echo ""
else
    echo ""
    echo "========================================"
    echo "❌ ОШИБКА ПРОШИВКИ"
    echo "========================================"
    echo ""
    echo "Возможные решения:"
    echo "1. Нажмите и держите кнопку RESET на Arduino"
    echo "2. Попробуйте другую скорость: -b 115200"
    echo "3. Переподключите USB кабель"
    echo ""
    exit 1
fi