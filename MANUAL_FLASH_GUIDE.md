# Ручная прошивка Arduino

## Быстрый старт

### Способ 1: Использовать скрипт (РЕКОМЕНДУЕТСЯ)
```bash
cd /home/kkv/prj/fan_control
./manual_flash.sh
```

Скрипт автоматически:
- Проверит подключение Arduino
- Найдет HEX файл
- Запустит прошивку
- Покажет результат

### Способ 2: Прямая команда avrdude

```bash
# Найти HEX файл
find /tmp -name "arduino_d9_control.ino.hex" -type f | sort -r | head -1

# Прошить (замените путь на найденный)
sudo avrdude -p m328p -c arduino -P /dev/ttyUSB0 -b 57600 -U flash:w:/tmp/arduino_build_706800/arduino_d9_control.ino.hex:i
```

### Способ 3: С Different скоростью

Если 57600 не работает, попробуйте:
```bash
sudo avrdude -p m328p -c arduino -P /dev/ttyUSB0 -b 115200 -U flash:w:HEX_FILE:i
```

## Если прошивка не начинается

### Проблема: "not in sync: resp=0x00"

**Решение:**
1. Запустите команду прошивки
2.Immediately нажмите и держите кнопку RESET на Arduino Nano
3. Держите 2-3 секунды
4. Отпустите когда увидите "writing flash" в логе

### Проблема: "unable to open programmer"

**Решение:**
1. Проверьте что Arduino подключен: `ls -la /dev/ttyUSB0`
2. Переподключите USB кабель
3. Проверьте права: `sudo usermod -a -G dialout $USER` (затем перелогиньтесь)

## Проверка после прошивки

```bash
python3 -c "
import serial
import time
ser = serial.Serial('/dev/ttyUSB0', 9600, timeout=2)
time.sleep(2)
print('Ответ от Arduino:', ser.readline().decode().strip())
ser.close()
"
```

Должно вывести: `Ответ от Arduino: READY`

## Порт по умолчанию

**`/dev/ttyUSB0`**

Если у вас другой порт, найдите его:
```bash
ls /dev/ttyUSB* /dev/ttyACM*
```

И используйте в командах вместо `/dev/ttyUSB0`

## Готовые файлы

- HEX файл уже скомпилирован в `/tmp/arduino_build_*/arduino_d9_control.ino.hex`
- Скрипты:
  - `simple_flash.sh` - автоматическая прошивка
  - `manual_flash.sh` - интерактивная прошивка с подсказками
  - `direct_flash.sh` - проба разных скоростей

## Все команды в одном месте

```bash
# 1. Проверить подключение
ls -la /dev/ttyUSB0

# 2. Найти HEX файл
find /tmp -name "*.hex" -type f | grep arduino | sort -r | head -1

# 3. Прошить
sudo avrdude -p m328p -c arduino -P /dev/ttyUSB0 -b 57600 -U flash:w:HEX_FILE:i

# 4. Проверить
python3 gui_control.py
```

---

**Важно:** Arduino IDE может не работать из-за проблем с файлами, но прямая прошивка через avrdude работает отлично!