# Прошивка независимого двойного PWM

## 🚀 Быстрая прошивка:

### Вариант 1: Использовать скрипт
```bash
cd /home/kkv/prj/fan_control
./flash_independent_dual.sh
```

### Вариант 2: Вручную через Arduino IDE
1. Откройте файл: `/home/kkv/prj/fan_control/independent_dual_pwm/arduino_independent_dual_pwm.ino`
2. Настройки:
   - Board: **Arduino Nano**
   - Processor: **ATmega328P (Old Bootloader)**
   - Port: **/dev/ttyUSB0**
3. Нажмите "Загрузить"

### Вариант 3: Командная строка (если Arduino IDE не работает)
```bash
# Компиляция
cd /home/kkv/prj/fan_control
arduino --verify --board arduino:avr:uno independent_dual_pwm/arduino_independent_dual_pwm.ino

# Найти HEX файл
find /tmp -name "arduino_independent_dual_pwm.ino.hex" -type f | sort -r | head -1

# Прошивка (замените путь на найденный)
sudo avrdude -p m328p -c arduino -P /dev/ttyUSB0 -b 57600 -U flash:w:HEX_FILE:i
```

## 📝 Что прошито:

### Команды:
- `SET9 <value>` - управление D9 (MOSFET), 0-255
- `SET10 <value>` - управление D10 (синий провод), 0-255
- `STATUS` - показывает оба значения: `STATUS 100,150`
- `RPM` - скорость вращения: `RPM 2500`
- `ON` - включить оба на 255
- `OFF` - выключить оба (0)
- `STOP` - экстренная остановка

### Автоматически:
- Каждую секунду: `OK` (heartbeat)
- Каждые 2 секунды: `RPM: 2500` (скорость)

## 🔌 Подключение:

```
+12V (Красный) → Кулер
                |
Arduino D10 → [Синий] (PWM вход кулера)
                |
Arduino D2 ← [Жёлтый] (Тахометр)
                |
Arduino GND → [Чёрный] (Земля)

Arduino D9 → IRF520N Gate (MOSFET)
```

## ⚡ Если Arduino не отвечает:

1. **Проверьте подключение:**
   ```bash
   ls -la /dev/ttyUSB0
   ```

2. **Переподключите USB кабель**

3. **Нажмите кнопку RESET на Arduino** во время прошивки

4. **Попробуйте другой USB порт**

5. **Используйте Arduino IDE вручную** - иногда работает лучше

## 📊 Параметры прошивки:

- **Размер**: 5776 байт (17% памяти)
- **RAM**: 294 байта (14%)
- **Порт**: /dev/ttyUSB0
- **Чип**: ATmega328P

---

**Готово к прошивке!** 🚀