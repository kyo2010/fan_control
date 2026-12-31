# Исправление проблемы с bootloader

## Проблема
Arduino не отвечает при попытке прошивки:
```
avrdude error: programmer is not responding
```

## Причина
Arduino Nano (CH340) требует входа в bootloader режим для прошивки.

## Решение 1: Автоматический вход в bootloader (если支持)

Некоторые Arduino Nano имеют автоматический DTR reset. Попробуем с другой скоростью:

```bash
# Попробовать с другой скоростью
sudo avrdude -p m328p -c arduino -P /dev/ttyUSB0 -b 57600 -U flash:w:/tmp/arduino_build_753009/arduino_d9_control.ino.hex:i

# Или с 19200
sudo avrdude -p m328p -c arduino -P /dev/ttyUSB0 -b 19200 -U flash:w:/tmp/arduino_build_753009/arduino_d9_control.ino.hex:i
```

## Решение 2: Ручной вход в bootloader режим

### Для Arduino Nano с CH340:

1. **Откройте Arduino IDE**
2. **Выберите плату:**
   - Tools → Board → Arduino Nano
3. **Выберите процессор:**
   - Tools → Processor → ATmega328P (Old Bootloader)
4. **Выберите порт:**
   - Tools → Port → /dev/ttyUSB0
5. **Нажмите "Загрузить"** (→)
6. **Когда в логе появится "Uploading...", нажмите и держите кнопку RESET на Arduino Nano**
7. **Отпустите кнопку через 1-2 секунды**

### Альтернатива - вручную через avrdude:

```bash
# 1. Зажмите кнопку RESET на Arduino Nano
# 2. Не отпуская, выполните:
sudo avrdude -p m328p -c arduino -P /dev/ttyUSB0 -b 57600 -U flash:w:/tmp/arduino_build_753009/arduino_d9_control.ino.hex:i

# 3. Отпустите кнопку RESET когда увидите "avrdude: writing flash"
```

## Решение 3: Использовать USBasp или другой programmer

Если у вас есть USBasp программатор:

```bash
sudo avrdude -c usbasp -p m328p -U flash:w:/tmp/arduino_build_753009/arduino_d9_control.ino.hex:i
```

## Решение 4:Arduino IDE (графический способ)

1. Откройте Arduino IDE
2. File → Open → `/home/kkv/prj/fan_control/arduino_d9_control.ino`
3. Tools → Board → Arduino Nano
4. Tools → Processor → ATmega328P (Old Bootloader)
5. Tools → Port → /dev/ttyUSB0
6. Нажмите кнопку "Загрузить" (стрелка вправо →)
7. Когда в логе появится "Uploading...", быстро нажмите и отпустите кнопку RESET на Arduino

## Проверка после прошивки

После успешной прошивки:

```bash
# Проверить что Arduino отвечает
python3 -c "
import serial
import time
ser = serial.Serial('/dev/ttyUSB0', 9600, timeout=2)
time.sleep(2)
response = ser.readline().decode().strip()
print('Ответ от Arduino:', response)
ser.close()
"
```

Должно вывести: `Ответ от Arduino: READY`

## Быстрая команда для прошивки

```bash
# Если Arduino в режиме bootloader:
sudo avrdude -p m328p -c arduino -P /dev/ttyUSB0 -b 57600 -U flash:w:/tmp/arduino_build_753009/arduino_d9_control.ino.hex:i -v
```

## Если ничего не помогло

1. **Проверьте кабель USB** - иногда кабель для зарядки не работает для данных
2. **Попробуйте другой USB порт**
3. **Переустановите драйверы CH340:**
   ```bash
   sudo apt-get purge --auto-remove ch341
   sudo apt-get install ch341-tools
   ```
4. **Прошейте через другой компьютер** если есть возможность

---

**Готовый HEX файл:** `/tmp/arduino_build_753009/arduino_d9_control.ino.hex`
**Размер:** 13 KB
**Память:** 14% (4682/32256 байт)