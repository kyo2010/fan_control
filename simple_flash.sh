#!/bin/bash

# Простая прошивка Arduino напрямую через avrdude

echo "========================================"
echo "Прямая прошивка Arduino"
echo "========================================"
echo ""

# Найти последний скомпилированный HEX файл
HEX_FILE=$(find /tmp -name "arduino_d9_control.ino.hex" -type f 2>/dev/null | sort -r | head -1)

if [ -z "$HEX_FILE" ]; then
    echo "HEX файл не найден!"
    exit 1
fi

echo "HEX файл: $HEX_FILE"
echo "Размер: $(ls -lh $HEX_FILE | awk '{print $5}')"
echo ""

# Проверить подключение Arduino
if [ ! -e /dev/ttyUSB0 ]; then
    echo "Arduino не найден на /dev/ttyUSB0"
    echo "Подключенные USB устройства:"
    ls /dev/ttyUSB* /dev/ttyACM* 2>/dev/null || echo "Нет USB последовательных портов"
    exit 1
fi

echo "Arduino найден на /dev/ttyUSB0"
echo ""
echo "Запускаю прошивку..."
echo "Если не работает, нажмите и держите кнопку RESET на Arduino"
echo ""

# Прошивка с Different settings
sudo avrdude -p m328p -c arduino -P /dev/ttyUSB0 -b 57600 -U flash:w:$HEX_FILE:i

if [ $? -eq 0 ]; then
    echo ""
    echo "✓ ПРОШИВКА УСПЕШНА!"
    echo ""
    echo "Теперь запустите GUI:"
    echo "  python3 gui_control.py"
else
    echo ""
    echo "✗ Ошибка прошивки"
    echo ""
    echo "Попробуйте:"
    echo "1. manual_flash.sh с кнопкой RESET"
    echo "2. Другой USB порт"
    echo "3. Arduino IDE вручную"
fi