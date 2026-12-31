#!/bin/bash
# Скрипт для прошивки Arduino через avrdude напрямую

PORT="/dev/ttyUSB0"
BOARD="arduino:avr:uno"
SKETCH="arduino_d9_control.ino"

echo "Компиляция скетча..."
cd /home/kkv/prj/fan_control
arduino --verify --board $BOARD $SKETCH

if [ $? -ne 0 ]; then
    echo "Ошибка компиляции!"
    exit 1
fi

echo ""
echo "Поиск скомпилированного файла..."
HEX_FILE=$(find /tmp -name "*.hex" -type f 2>/dev/null | grep arduino | head -1)

if [ -z "$HEX_FILE" ]; then
    echo "HEX файл не найден!"
    exit 1
fi

echo "Найден HEX файл: $HEX_FILE"
echo ""
echo "Прошивка Arduino на порту $PORT..."
echo "Убедитесь, что Arduino в режиме bootloadera (если нужно)"
echo ""

sudo avrdude -p m328p -c arduino -P $PORT -b 115200 -U flash:w:$HEX_FILE:i -v

if [ $? -eq 0 ]; then
    echo ""
    echo "✓ Прошивка успешно загружена!"
else
    echo ""
    echo "✗ Ошибка прошивки"
    exit 1
fi
