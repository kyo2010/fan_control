#!/bin/bash

# Скрипт установки и запуска проекта Arduino D9 Control

set -e

echo "========================================"
echo "Arduino D9 Control - Установка"
echo "========================================"
echo ""

# Цвета для вывода
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Проверка Python
echo "1. Проверка Python..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version)
    echo -e "${GREEN}✓${NC} Python найден: $PYTHON_VERSION"
else
    echo -e "${RED}✗${NC} Python 3 не найден. Установите: sudo apt-get install python3"
    exit 1
fi

# Проверка tkinter
echo "2. Проверка tkinter..."
if python3 -c "import tkinter" 2>/dev/null; then
    echo -e "${GREEN}✓${NC} tkinter доступен"
else
    echo -e "${YELLOW}⚠${NC} tkinter не найден. Устанавливаю..."
    sudo apt-get update && sudo apt-get install -y python3-tk
fi

# Проверка PySerial
echo "3. Проверка PySerial..."
if python3 -c "import serial" 2>/dev/null; then
    echo -e "${GREEN}✓${NC} PySerial установлен"
else
    echo -e "${YELLOW}⚠${NC} PySerial не найден. Устанавливаю..."
    pip3 install --break-system-packages pyserial
fi

# Проверка Arduino
echo "4. Проверка Arduino IDE..."
if command -v arduino &> /dev/null; then
    echo -e "${GREEN}✓${NC} Arduino IDE найден"
else
    echo -e "${YELLOW}⚠${NC} Arduino IDE не найден"
    echo "  Установите: sudo apt-get install arduino"
fi

# Проверка USB порта
echo "5. Проверка USB порта..."
if ls /dev/ttyUSB* 1> /dev/null 2>&1; then
    PORT=$(ls /dev/ttyUSB* | head -n1)
    echo -e "${GREEN}✓${NC} Найден USB порт: $PORT"
    
    # Проверка прав доступа
    if [ -r "$PORT" ] && [ -w "$PORT" ]; then
        echo -e "${GREEN}✓${NC} Права доступа к порту есть"
    else
        echo -e "${YELLOW}⚠${NC} Нет прав доступа к порту"
        echo "  Выполните: sudo usermod -a -G dialout \$USER"
        echo "  Затем выйдите из системы и войдите снова"
    fi
else
    echo -e "${YELLOW}⚠${NC} USB порт не найден"
    echo "  Подключите Arduino и установите драйверы"
fi

echo ""
echo "========================================"
echo "Прошивка Arduino"
echo "========================================"
echo ""
echo "Выберите способ прошивки:"
echo "1. Автоматически (через командную строку)"
echo "2. Вручную (открыть в Arduino IDE)"
echo "3. Пропустить (прошить позже)"
echo ""
read -p "Ваш выбор (1-3): " UPLOAD_CHOICE

case $UPLOAD_CHOICE in
    1)
        echo ""
        echo "Пытаюсь прошить Arduino автоматически..."
        if ls /dev/ttyUSB* 1> /dev/null 2>&1; then
            PORT=$(ls /dev/ttyUSB* | head -n1)
            cd "$(dirname "$0")"
            arduino --upload --board arduino:avr:uno --port "$PORT" arduino_d9_control.ino
            
            if [ $? -eq 0 ]; then
                echo -e "${GREEN}✓${NC} Прошивка успешно загружена!"
            else
                echo -e "${RED}✗${NC} Ошибка прошивки"
                echo "Попробуйте вариант 2 (Arduino IDE)"
            fi
        else
            echo -e "${RED}✗${NC} USB порт не найден"
        fi
        ;;
    2)
        echo ""
        echo "Открываю Arduino IDE..."
        arduino arduino_d9_control.ino &
        echo -e "${GREEN}✓${NC} Arduino IDE запущен"
        echo ""
        echo "В Arduino IDE:"
        echo "1. Выберите плату: Arduino Uno"
        echo "2. Выберите порт: /dev/ttyUSB0 (или COM3 на Windows)"
        echo "3. Нажмите кнопку 'Загрузить' (→)"
        ;;
    3)
        echo ""
        echo -e "${YELLOW}⚠${NC} Пропущено. Прошейте Arduino позже."
        ;;
    *)
        echo -e "${RED}✗${NC} Неверный выбор"
        ;;
esac

echo ""
echo "========================================"
echo "Запуск GUI"
echo "========================================"
echo ""
read -p "Запустить GUI сейчас? (y/n): " RUN_GUI

if [[ $RUN_GUI =~ ^[Yy]$ ]]; then
    echo ""
    echo "Запускаю GUI..."
    cd "$(dirname "$0")"
    python3 gui_control.py &
    GUI_PID=$!
    echo -e "${GREEN}✓${NC} GUI запущен (PID: $GUI_PID)"
    echo ""
    echo "В GUI:"
    echo "1. Выберите порт из списка"
    echo "2. Нажмите 'Подключить'"
    echo "3. Начните управление!"
else
    echo ""
    echo "GUI можно запустить командой:"
    echo "  python3 gui_control.py"
fi

echo ""
echo "========================================"
echo "Установка завершена!"
echo "========================================"
echo ""
echo "Файлы проекта:"
ls -lh *.ino *.py *.md requirements.txt 2>/dev/null || true
echo ""
echo "Документация:"
echo "  - QUICKSTART.md      : Быстрый старт"
echo "  - README.md          : Документация пользователя"
echo "  - SPECIFICATION.md   : Мастер-спецификация"
echo "  - FINAL_STATUS.md    : Финальный статус"
echo ""