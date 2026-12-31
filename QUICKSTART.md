# Быстрый старт

## Что создано

✅ **arduino_d9_control.ino** - прошивка для Arduino  
✅ **gui_control.py** - графический интерфейс на Python  
✅ **SPECIFICATION.md** - полная мастер-спецификация  
✅ **README.md** - документация пользователя  
✅ **requirements.txt** - зависимости Python  

## Установка и запуск

### 1. Прошивка Arduino

Arduino подключен к `/dev/ttyUSB0`. Прошивка уже скомпилирована и готова к загрузке:

```bash
cd /home/kkv/prj/fan_control
arduino --upload --board arduino:avr:uno --port /dev/ttyUSB0 arduino_d9_control.ino
```

Или через Arduino IDE:
1. Откройте `arduino_d9_control.ino`
2. Выберите: Плата → Arduino Uno
3. Выберите: Порт → /dev/ttyUSB0 (или COM3 на Windows)
4. Нажмите кнопку "Загрузить" (→)

### 2. Запуск GUI

```bash
cd /home/kkv/prj/fan_control
python3 gui_control.py
```

GUI уже запущен в фоновом режиме!

## Использование

1. **Подключение**: 
   - Выберите порт в выпадающем списке
   - Нажмите "Подключить"
   - Дождитесь сообщения "Arduino готов к работе"

2. **Управление**:
   - **Слайдер** - плавная регулировка PWM (0-255)
   - **ВКЛ (255)** - включить на максимум
   - **ВЫКЛ (0)** - выключить
   - **Применить** - установить значение из слайдера

3. **Экстренная остановка**:
   - Красная кнопка "⚠ ЭКСТРЕННАЯ ОСТАНОВКА ⚠"
   - Немедленно устанавливает PWM в 0

4. **Лог событий**:
   - Все команды и ответы отображаются с временными метками

## Аппаратное подключение

```
Arduino Uno/Nano          IRF520N MOSFET Driver
─────────────────         ─────────────────────
D9 (PWM)              →   Gate (G)
GND                   →   Source (S)
                          Drain (D) → Нагрузка → Питание+
```

**Важно**: 
- Подключите общий GND между Arduino и драйвером
- Для индуктивной нагрузки (двигатель) используйте защитный диод
- IRF520N рассчитан на токи до 30A и напряжения до 100V

## Протокол управления

Arduino принимает команды через USB (9600 бод):

| Команда | Действие |
|---------|----------|
| `ON` | Включить (PWM=255) |
| `OFF` | Выключить (PWM=0) |
| `SET 128` | Установить значение |
| `STATUS` | Запросить текущее значение |
| `STOP` | Экстренная остановка |

## Troubleshooting

**Arduino не подключается:**
```bash
# Проверить доступ к порту
ls -la /dev/ttyUSB0

# Добавить пользователя в группу dialout
sudo usermod -a -G dialout $USER
# Перелогиниться после этого
```

**GUI не запускается:**
```bash
# Установить tkinter
sudo apt-get install python3-tk
```

**PySerial не найден:**
```bash
pip3 install --break-system-packages pyserial
```

## Тестирование связи

Можно тестировать напрямую через serial:

```python
import serial
import time

ser = serial.Serial('/dev/ttyUSB0', 9600, timeout=1)
time.sleep(2)

# Прочитать READY сообщение
print(ser.readline().decode().strip())

# Отправить команду
ser.write(b'ON\n')
print(ser.readline().decode().strip())

ser.close()
```

## Файлы проекта

```
/home/kkv/prj/fan_control/
├── arduino_d9_control.ino    # Прошивка Arduino
├── gui_control.py            # GUI приложение
├── SPECIFICATION.md          # Мастер-спецификация
├── README.md                 # Документация
├── QUICKSTART.md            # Этот файл
└── requirements.txt         # Зависимости Python
```

## Безопасность

⚠ **ВАЖНО**:
- Проверяйте полярность подключения
- Используйте предохранитель
- Не превышайте максимальные токи IRF520N
- Обеспечьте охлаждение MOSFET при больших токах
- Используйте экстренную остановку в критических ситуациях

---

**Готово к использованию!** 🚀