#!/bin/bash

# Ручная прошивка Arduino - используйте когда нужно перепрошить

echo "========================================"
echo "Ручная прошивка Arduino"
echo "========================================"
echo ""

# Проверка подключения
if [ ! -e /dev/ttyUSB0 ]; then
    echo "❌ Arduino не найден на /dev/ttyUSB0"
    echo ""
    echo "Подключенные USB последовательные порты:"
    ls /dev/ttyUSB* /dev/ttyACM* 2>/dev/null || echo "  Нет портов"
    echo ""
    echo "Подключите Arduino и попробуйте снова"
    exit 1
fi

echo "✓ Arduino найден на /dev/ttyUSB0"
echo ""

# Найти HEX файл
HEX_FILE=$(find /tmp -name "arduino_d9_control.ino.hex" -type f 2>/dev/null | sort -r | head -1)

if [ -z "$HEX_FILE" ]; then
    echo "❌ HEX файл не найден!"
    echo "Сначала скомпилируйте скетч через Arduino IDE"
    exit 1
fi

echo "✓ HEX файл найден:"
echo "  $HEX_FILE"
echo "  Размер: $(ls -lh $HEX_FILE | awk '{print $5}')"
echo ""

echo "========================================"
echo "ВАЖНО: Если прошивка не начинается,"
echo "нажмите и держите кнопку RESET на Arduino"
echo "через 2-3 секунды после запуска команды"
echo "========================================"
echo ""

read -p "Нажмите Enter для начала прошивки..."

# Прошивка
sudo avrdude -p m328p -c arduino -P /dev/ttyUSB0 -b 57600 -U flash:w:$HEX_FILE:i

if [ $? -eq 0 ]; then
    echo ""
    echo "✓ ПРОШИВКА УСПЕШНО ЗАВЕРШЕНА!"
    echo ""
    echo "Arduino теперь готова к работе"
    echo "Запустите GUI: python3 gui_control.py"
else
    echo ""
    echo "✗ ОШИБКА ПРОШИВКИ"
    echo ""
    echo "Попробуйте:"
    echo "1. Нажать и держать кнопку RESET на Arduino"
    echo "2. Переподключить USB кабель"
    echo "3. Попробовать другую скорость:"
    echo "   sudo avrdude -p m328p -c arduino -P /dev/ttyUSB0 -b 115200 -U flash:w:$HEX_FILE:i"
fi