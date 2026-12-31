# arduino_d9_control — прошивка Arduino Nano

## Актуальный скетч

**`arduino_d9_control.ino`** — единственный, который нужно компилировать и прошивать.

- PWM **25 кГц на D9** (OC1A, Timer1, TOP=ICR1=639) — синий провод
  вентилятора напрямую, БЕЗ резистора и MOSFET
- Тахометр на **D3** (INT1, 2 имп./оборот, RPM = count × 15, окно 2 сек)
- Протокол (9600 бод): `SET <0-100>`, `MAX <10-100>`, `GETMAX`, `STATUS`,
  `STATUS2`, `ON`, `OFF`/`STOP`
- EEPROM: адрес 0 — fanMax (макс. мощность), адрес 1 — последняя скорость
  (восстанавливается при старте)
- Авто-сообщения: `READY` при старте, `OK` heartbeat/сек, `RPM: <n>`/2 сек

Полное описание: [../SPECIFICATION.md](../SPECIFICATION.md)

## old_versions/ — архив

Старые скетчи (Dual PWM D9+D10, MOSFET, тахо на D2). **Не прошивать и не
копировать .ino обратно в корень этой папки** — Arduino IDE компилирует
все .ino в одной папке как один скетч!

## Прошивка

**ВНИМАНИЕ: АВТОЗАЛИВКИ НЕТ** — с платы Nano отпаян конденсатор
DTR→RESET (27.12.2026). Компиляция:

```bash
arduino --verify --board arduino:avr:uno \
  --pref build.path=/tmp/opencode/arduino_build arduino_d9_control.ino
```

Прошивка — вручную: запустить avrdude и **сразу жать кнопку Reset на Nano**
(подробно: SPECIFICATION.md §2.1 и §3.4).
