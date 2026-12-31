# Fan Control — управление вентилятором Martech DF1203812B2FN через Arduino Nano

**Мастер-спецификация (единственный актуальный документ)**: [SPECIFICATION.md](SPECIFICATION.md)

## Что это

Прямое управление майнинг-вентилятором MARTECH DF1203812B2FN (12V 4.5A,
Intel 4-wire PWM) по USB: **Arduino Nano** (PWM 25 кГц на D9 напрямую,
тахометр на D3) + **Python GUI** с контролем скорости, RPM, максимумом
мощности и авто-режимом по температуре GPU.

## Актуальные файлы

| Файл | Что |
|---|---|
| `SPECIFICATION.md` | мастер-спека: схема, прошивка, протокол, GUI, грабли |
| `arduino_d9_control/arduino_d9_control.ino` | единственный актуальный скетч |
| `arduino_d9_control/old_versions/` | архив старых скетчей (НЕ прошивать) |
| `gui_control.py` | GUI (Python 3 + tkinter + pyserial) |
| `tray_icon.py` | иконка системного трея (зелёный/красный вентилятор) |
| `fan_control_status.sh` | проверка состояния: GUI запущен?, параметры, опрос Arduino |

## Запуск GUI

```bash
python3 gui_control.py
```

GUI сам подключается к сохранённому порту при старте и синхронизирует
скорость/максимум с Arduino. Защита от второго экземпляра (flock).

## Прошивка — ВНИМАНИЕ: АВТОЗАЛИВКИ НЕТ!

С платы Nano **отпаян конденсатор DTR→RESET** (27.12.2026,详见 SPECIFICATION.md §2.1):
- открытие COM-порта больше не перезагружает Arduino (вентилятор не дёргается)
- но и avrdude не может сбросить плату сам: запускать команду и **сразу
  жать кнопку Reset на Nano** (SPECIFICATION.md §3.4)

## Исторические документы (НЕ актуальны)

Все остальные `.md` и `.sh` в этой папке (`UPDATE_v1.*`, `*_GUIDE`,
`FLASH_*`, `BOOTLOADER_FIX`, `PROJECT_SUMMARY`, `QUICKSTART`, `FINAL_STATUS`
и скрипты прошивки) — артефакты старых стадий проекта (Dual PWM на D9+D10,
MOSFET IRF520N, тахометр на D2, протокол SET9/SET10). **Смотреть только
SPECIFICATION.md.**
