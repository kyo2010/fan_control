# Arduino не найден - Инструкция

## Проблема
Система не может найти Arduino на USB порту.

## Диагностика

### Проверка подключения:
```bash
# Проверить все USB устройства
lsusb

# Проверить последовательные порты
ls -la /dev/ttyUSB* /dev/ttyACM* 2>/dev/null

# Проверить системные логи
dmesg | tail -50 | grep -i usb
```

## Решение

### 1. Проверьте физическое подключение
- ✓ Arduino подключен к USB порту
- ✓ Кабель рабочий (не только для зарядки)
- ✓ Порт USB работает

### 2. Проверка драйверов
```bash
# Для Arduino с CH340/CH341 чипом
sudo apt-get install libch341g

# Для Arduino с CP210x
sudo apt-get install libcp210x

# Переподключите Arduino после установки
```

### 3. Определение типа Arduino
```bash
# После подключения Arduino выполните:
lsusb | grep -i arduino
lsusb | grep -i "2341\|1a86\|10c4"
```

### 4. Ручная прошивка через Arduino IDE

Если USB не определяется в командной строке:

1. **Откройте Arduino IDE:**
   ```bash
   arduino
   ```

2. **Загрузите скетч:**
   - File → Open → `/home/kkv/prj/fan_control/arduino_d9_control.ino`

3. **Выберите плату:**
   - Tools → Board → Arduino Uno

4. **Выберите порт:**
   - Tools → Port → /dev/ttyUSB0 (или другой доступный)
   - Если порты не видны, переподключите Arduino

5. **Загрузите прошивку:**
   - Нажмите кнопку "Загрузить" (→) или Ctrl+U

### 5. Альтернативная прошивка через avrdude

Если знаете правильный порт:

```bash
# Найти актуальный порт
ls /dev/ttyUSB*

# Заменить PORT на найденный
PORT=/dev/ttyUSB0
HEX_FILE=/tmp/arduino_build_753009/arduino_d9_control.ino.hex

# Прошить
sudo avrdude -p m328p -c arduino -P $PORT -b 115200 -U flash:w:$HEX_FILE:i
```

### 6. Использование bootloadera режима

Некоторые Arduino требуют входа в bootloader режим:

1. **Зажмите кнопку Boot** на Arduino
2. **Подключите USB** (не отпуская кнопку)
3. **Отпустите кнопку** через 1-2 секунды
4. **Проверьте порт:**
   ```bash
   ls /dev/ttyACM*  # должен появиться новый порт
   ```
5. **Прошейте:**
   ```bash
   sudo avrdude -p m328p -c arduino -P /dev/ttyACM0 -b 115200 -U flash:w:/tmp/arduino_build_753009/arduino_d9_control.ino.hex:i
   ```

### 7. Проверка прав доступа

```bash
# Добавить пользователя в группу dialout
sudo usermod -a -G dialout $USER

# Выйти и войти снова
# Или просто перелогиниться

# Проверить группу
groups $USER  # должна содержать dialout
```

### 8. Тестовый скетч для проверки связи

Создайте простой скетч для теста:

```cpp
void setup() {
  Serial.begin(9600);
  pinMode(9, OUTPUT);
  Serial.println("Arduino Test Ready");
}

void loop() {
  digitalWrite(9, HIGH);
  delay(1000);
  digitalWrite(9, LOW);
  delay(1000);
  Serial.println("LED Blink");
}
```

## Быстрая помощь

### Если Arduino Nano/Mini:
- Используют чип CH340 или CP2102
-可能需要 установить драйверы

### Если Arduino Micro/Leonardo:
- Используют ATmega32U4
- Могут требовать другогоbootloader

### Если не работает:
1. Попробуйте другой USB кабель
2. Попробуйте другой USB порт
3. Попробуйте на другом компьютере
4. Проверьте Device Manager (Windows) или lsusb (Linux)

## Готовые файлы

Все файлы скомпилированы и готовы:
- `/tmp/arduino_build_753009/arduino_d9_control.ino.hex` - готовая прошивка
- Размер: 13 KB
- Память: 14% (4682/32256 байт)

## После успешной прошивки

1. Откройте Arduino IDE или используйте GUI
2. Подключитесь к порту
3. Отправьте команду `STATUS` для проверки
4. Arduino должна ответить `STATUS 0`

---

**Нужна помощь?** Проверьте вывод команд диагностики выше и сообщите, что видите.