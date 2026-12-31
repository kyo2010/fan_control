# Инструкция по прошивке Arduino без Arduino IDE

## Проблема
Arduino не отвечает при автоматической прошивке через Arduino IDE или командную строку.

## Решение 1: Прямая прошивка через avrdude

```bash
cd /home/kkv/prj/fan_control
./direct_flash.sh
```

Этот скрипт автоматически:
- Найдет скомпилированный HEX файл
- Попробует разные скорости (57600, 115200, 19200, 9600)
- Прошьет Arduino

## Решение 2: Ручная прошивка с кнопкой RESET

1. **Найдите кнопку RESET на Arduino Nano** (маленькая кнопка рядом с USB)

2. **Нажмите и держите кнопку RESET**

3. **Выполните прошивку в другом терминале:**
   ```bash
   sudo avrdude -p m328p -c arduino -P /dev/ttyUSB0 -b 57600 -U flash:w:/tmp/arduino_build_*/arduino_d9_control.ino.hex:i
   ```

4. **Отпустите кнопку RESET через 2-3 секунды** когда увидите "writing flash"

## Решение 3: Использование Arduino Nano вместо Uno

Arduino Nano может требовать других настроек:

```bash
sudo avrdude -p m328p -c arduino -P /dev/ttyUSB0 -b 57600 -U flash:w:HEX_FILE:i
```

Или в Arduino IDE:
- Tools → Board → **Arduino Nano**
- Tools → Processor → **ATmega328P (Old Bootloader)**
- Tools → Port → /dev/ttyUSB0

## Решение 4: Проверка cable и ports

```bash
# Проверить что Arduino подключен
ls -la /dev/ttyUSB*

# Проверить USB устройства
lsusb | grep -i "ch34\|arduino\|2341"

# Если порт не /dev/ttyUSB0, найдите правильный:
ls /dev/ttyUSB* /dev/ttyACM* 2>/dev/null
```

## Решение 5: Сброс Arduino

1. Отключите Arduino от USB
2. Подождите 5 секунд
3. Подключите обратно
4. Попробуйте прошивку снова

## Готовые файлы

HEX файл уже скомпилирован и находится здесь:
```bash
find /tmp -name "arduino_d9_control.ino.hex" -type f
```

## Быстрая команда для прошивки

Замените `HEX_FILE` на найденный путь:

```bash
sudo avrdude -p m328p -c arduino -P /dev/ttyUSB0 -b 57600 -U flash:w:HEX_FILE:i -v
```

## Если ничего не помогло

1. **Попробуйте другой USB кабель** (иногда кабели только для зарядки)
2. **Попробуйте другой USB порт** на компьютере
3. **Переустановите драйверы CH340:**
   ```bash
   sudo apt-get install --reinstall ch341-tools
   ```
4. **Используйте другой компьютер** если есть возможность

## Проверка после прошивки

После успешной прошивки проверьте что Arduino отвечает:

```bash
python3 -c "
import serial
import time
ser = serial.Serial('/dev/ttyUSB0', 9600, timeout=2)
time.sleep(2)
print('Ответ:', ser.readline().decode().strip())
ser.close()
"
```

Должно вывести: `Ответ: READY`

---

**Создано**: 27 декабря 2026