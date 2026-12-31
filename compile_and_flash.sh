#!/bin/bash

# Компиляция и прошивка Arduino

set -e

echo "========================================"
echo "Компиляция и прошивка Arduino"
echo "========================================"
echo ""

cd /home/kkv/prj/fan_control

# Компиляция
echo "1. Компиляция скетча..."
arduino --verify --board arduino:avr:uno arduino_d9_control.ino

echo ""
echo "2. Поиск HEX файла..."
HEX_FILE=$(find /tmp -name "arduino_d9_control.ino.hex" -type f 2>/dev/null | sort -r | head -1)

if [ -z "$HEX_FILE" ]; then
    echo "❌ HEX файл не найден!"
    exit 1
fi

echo "✓ Найден: $HEX_FILE"
echo "  Размер: $(ls -lh $HEX_FILE | awk '{print $5}')"
echo ""

# Проверка подключения
if [ ! -e /dev/ttyUSB0 ]; then
    echo "❌ Arduino не найден на /dev/ttyUSB0"
    exit 1
fi

echo "3. Прошивка Arduino на /dev/ttyUSB0..."
echo ""

sudo avrdude -p m328p -c arduino -P /dev/ttyUSB0 -b 57600 -U flash:w:$HEX_FILE:i

if [ $? -eq 0 ]; then
    echo ""
    echo "✓ ПРОШИВКА УСПЕШНА!"
    echo ""
    echo "Arduino теперь использует:"
    echo "  - Минимальное значение: 10"
    echo "  - Значение по умолчанию: 10"
    echo "  - Хранение текущего значения"
    echo ""
    echo "Запустите GUI: python3 gui_control.py"
else
    echo ""
    echo "✗ ОШИБКА ПРОШИВКИ"
    exit 1
fi