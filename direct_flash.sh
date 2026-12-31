#!/bin/bash

# Прямая прошивка Arduino без Arduino IDE

PORT="/dev/ttyUSB0"
HEX_FILE=$(find /tmp -name "arduino_d9_control.ino.hex" -type f 2>/dev/null | sort -r | head -1)

if [ -z "$HEX_FILE" ]; then
    echo "Ошибка: HEX файл не найден. Компилируем скетч..."
    cd /home/kkv/prj/fan_control
    arduino --verify --board arduino:avr:uno arduino_d9_control.ino
    HEX_FILE=$(find /tmp -name "arduino_d9_control.ino.hex" -type f 2>/dev/null | sort -r | head -1)
fi

echo "Используем HEX файл: $HEX_FILE"
echo "Порт: $PORT"
echo ""
echo "Пробуем прошивку с разными настройками..."
echo ""

# Пробуем с Different baud rates and protocols
for BAUD in 57600 115200 19200 9600; do
    echo "Попытка с baud rate: $BAUD"
    sudo avrdude -p m328p -c arduino -P $PORT -b $BAUD -U flash:w:$HEX_FILE:i -v 2>&1 | tail -5
    
    if [ ${PIPESTATUS[0]} -eq 0 ]; then
        echo "✓ Успех с baud rate $BAUD"
        exit 0
    fi
    echo ""
done

echo ""
echo "Все попытки не удались."
echo "Попробуйте:"
echo "1. Нажать и держать кнопку RESET на Arduino во время прошивки"
echo "2. Или использовать Arduino Nano вместо Uno в настройках"
echo ""
echo "Альтернатива: Используйте Arduino IDE вручную:"
echo "  - Tools > Board > Arduino Nano"
echo "  - Tools > Processor > ATmega328P (Old Bootloader)"
echo "  - Tools > Port > /dev/ttyUSB0"
echo "  - Нажмите Загрузить"