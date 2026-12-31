/*
 * Fan Control - Martech DF1203812B2FN (майнинг-вентилятор 12V 4.5A, Antminer)
 *
 * Управление по интерфейсу Intel 4-wire (БЕЗ MOSFET, напрямую):
 *   D9  - синий провод вентилятора (PWM вход), 25 кГц, напрямую (без резистора)
 *   D3  - жёлтый провод вентилятора (FG тахометр), 2 импульса на оборот
 *
 * Подключение вентилятора:
 *   Красный  -> +12V БП (напрямую, БП на 5-6А+)
 *   Чёрный   -> GND БП И GND Arduino (общая земля обязательна!)
 *   Синий    -> D9 (напрямую; внутри вентилятора подтяжка ~5-6В)
 *   Жёлтый   -> D3 (внутренняя подтяжка INPUT_PULLUP)
 *
 * ВАЖНО: пины D9 обязательно pinMode(OUTPUT) - без этого таймер не ведёт
 * линию, и подтяжка вентилятора держит её в "1" (вентилятор всегда 100%).
 *
 * Протокол (9600 бод, команды с \n):
 *   SET <0-100>  - скорость вентилятора в процентах (0-100 шкала GUI)
 *   MAX <10-100> - максимальная мощность, % (режет SET пропорционально),
 *                  хранится в EEPROM (адрес 0)
 *   GETMAX       -> GETMAX <max>
 *   AUTO <0|1>   - состояние авто-режима GPU (GUI), хранится в EEPROM
 *                  (адрес 2), ответ OK AUTO <0|1>
 *   GETAUTO      -> GETAUTO <0|1>
 *   STATUS       -> STATUS <pct>
 *   STATUS2      -> STATUS2 <rpm>
 *   ON           - 100% ( = максимум )
 *   OFF / STOP   - 0% (полная остановка)
 *   любая другая -> ERR
 *
 * Автоматически:
 *   - при старте:      READY
 *   - каждую секунду:  OK (heartbeat)
 *   - каждые 2 секунды: RPM: <rpm>
 *
 * Память EEPROM: адрес 0 - fanMax, адрес 1 - последняя скорость,
 * адрес 2 - состояние авто-режима GPU (0/1).
 * Скорость и авто-режим восстанавливаются при старте (первый запуск -
 * 10% и авто выключен).
 */

#include <EEPROM.h>

const int PWM_PIN = 9;     // D9 - OC1A, PWM вход вентилятора (синий)
const int FG_PIN = 3;      // D3 - INT1, тахо-выход вентилятора (жёлтый)

int fanPct = 10;                    // заданная скорость, % (0-100), старт 10%
byte fanMax = 100;                  // максимальная мощность, % (в EEPROM, адрес 0)
byte fanAuto = 0;                   // авто-режим GPU 0/1 (в EEPROM, адрес 2)
volatile unsigned long fgCount = 0; // счётчик импульсов FG
volatile unsigned long lastRpm = 0; // последний рассчитанный RPM (окно 2 сек)
unsigned long lastPing = 0;         // время последнего PING от GUI (мигание LED)

void fgISR() {
  fgCount++;
}

// Рассчитать RPM по счётчику за окно 2 сек (единственный источник сброса)
unsigned long calcRPM() {
  noInterrupts();
  unsigned long count = fgCount;
  fgCount = 0;
  interrupts();
  lastRpm = count * 15UL;   // 2 имп./оборот, окно 2 сек: RPM = count * 15
  return lastRpm;
}

// Прочитать последний рассчитанный RPM (без сброса счётчика)
unsigned long readRPM() {
  noInterrupts();
  unsigned long rpm = lastRpm;
  interrupts();
  return rpm;
}

// Установить скорость вентилятора (0-100% шкалы, пропорционально fanMax)
void setFanPct(int pct) {
  if (pct < 0) pct = 0;
  if (pct > 100) pct = 100;
  fanPct = pct;
  // Реальная скважность = pct * fanMax / 100, затем в тики: * 640 / 100
  OCR1A = (unsigned long)pct * fanMax * 640UL / 10000UL;
  EEPROM.update(1, (byte)fanPct);   // запомнить (пишет только при изменении)
}

void setup() {
  // Максимальная мощность из EEPROM (если мусор/первый запуск - 100%)
  EEPROM.get(0, fanMax);
  if (fanMax < 10 || fanMax > 100) fanMax = 100;

  // Последняя скорость из EEPROM (адрес 1) - вентилятор не проседает
  // при перезапуске (раньше перезагрузка случалась по DTR при открытии
  // порта; конденсатор DTR->RESET отпаян 27.12.2026, защита оставлена)
  byte savedPct;
  EEPROM.get(1, savedPct);
  if (savedPct > 100) savedPct = 10;   // первый запуск / мусор -> 10%

  // Состояние авто-режима GPU из EEPROM (адрес 2)
  EEPROM.get(2, fanAuto);
  if (fanAuto > 1) fanAuto = 0;        // первый запуск / мусор -> выключен

  // Явно включаем выход (без этого нога остаётся входом!)
  pinMode(PWM_PIN, OUTPUT);

  // Индикаторный светодиод на пине 13 (LED_BUILTIN)
  pinMode(LED_BUILTIN, OUTPUT);
  digitalWrite(LED_BUILTIN, LOW);

  // Timer1: Fast PWM 25 кГц на D9 (OC1A)
  // WGM13:10 = 1110 (TOP=ICR1), неинвертирующий режим, прескалер 1
  TCCR1A = (1 << COM1A1) | (1 << WGM11);
  TCCR1B = (1 << WGM13) | (1 << WGM12) | (1 << CS10);
  ICR1 = 639;              // 16 МГц / (1 * 640) = 25000 Гц

  // FG тахометр: вход с подтяжкой, прерывание по фронту.
  // Включаем ДО разгона - контроль раскрутки идёт по тахо.
  pinMode(FG_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(FG_PIN), fgISR, RISING);

  // Пусковой разгон с контролем тахо: остановленный BLDC не стартует на
  // малой скважности (проверено: 25% скважности scale НЕ хватило, порог
  // выше). Если реальная скважность < 20% - стартуем с 30% шкалы и
  // поднимаем по +5% каждые 0.5 сек (потолок 50%), пока RPM не станет
  // >= 400; максимум 5 сек. Затем возвращаем сохранённую скорость.
  // Ноль (осознанный стоп) не трогаем. Пишем в OCR1A напрямую - разгон
  // не дёргает EEPROM.
  if (savedPct > 0 && savedPct * fanMax < 2000) {
    int rampPct = 30;
    unsigned long t0 = millis();
    unsigned long lastStep = t0;
    unsigned long windowStart = t0;
    noInterrupts(); fgCount = 0; interrupts();
    while (millis() - t0 < 5000) {
      unsigned long now = millis();
      if (now - windowStart >= 500) {
        noInterrupts();
        unsigned long c = fgCount;
        fgCount = 0;
        interrupts();
        windowStart = now;
        // 2 имп./оборот, окно 0.5 сек: RPM = c * 60
        if (c * 60UL >= 400UL) break;
      }
      if (now - lastStep >= 500 && rampPct < 50) {
        rampPct += 5;
        lastStep = now;
      }
      OCR1A = (unsigned long)rampPct * fanMax * 640UL / 10000UL;
      delay(20);
    }
  }

  setFanPct(savedPct);     // старт: последняя сохранённая скорость

  Serial.begin(9600);
  Serial.println("READY");
}

void loop() {
  // Индикаторный диод (пин 13): мигает раз в 3 сек, пока GUI подключен
  // (шлёт PING каждые 3 сек). Нет PING 8 сек (связь пропала) - диод-off.
  static unsigned long lastBlink = 0;
  static unsigned long blinkOnAt = 0;
  bool online = (lastPing != 0) && (millis() - lastPing) < 8000UL;
  if (online) {
    if (millis() - lastBlink >= 3000) {
      lastBlink = millis();
      blinkOnAt = lastBlink;
      digitalWrite(LED_BUILTIN, HIGH);
    }
    if (millis() - blinkOnAt >= 150) digitalWrite(LED_BUILTIN, LOW);
  } else {
    digitalWrite(LED_BUILTIN, LOW);
  }

  // Heartbeat каждую секунду
  static unsigned long lastHeartbeat = 0;
  if (millis() - lastHeartbeat >= 1000) {
    lastHeartbeat = millis();
    Serial.println("OK");
  }

  // RPM каждые 2 секунды (единственное место, где сбрасывается счётчик)
  static unsigned long lastRPM = 0;
  if (millis() - lastRPM >= 2000) {
    lastRPM = millis();
    Serial.print("RPM: ");
    Serial.println(calcRPM());
  }

  if (Serial.available() > 0) {
    String command = Serial.readStringUntil('\n');
    command.trim();
    command.toUpperCase();

    if (command.startsWith("SET ")) {
      int pct = command.substring(4).toInt();
      if (pct >= 0 && pct <= 100) {
        setFanPct(pct);
        Serial.println("OK");
      } else {
        Serial.println("ERR");
      }
    }
    else if (command.startsWith("MAX ")) {
      int m = command.substring(4).toInt();
      if (m >= 10 && m <= 100) {
        fanMax = (byte)m;
        EEPROM.update(0, fanMax);   // сохраняем между перезагрузками
        setFanPct(fanPct);          // переприменить текущую скорость
        Serial.print("OK MAX ");
        Serial.println(fanMax);
      } else {
        Serial.println("ERR");
      }
    }
    else if (command == "GETMAX") {
      Serial.print("GETMAX ");
      Serial.println(fanMax);
    }
    else if (command.startsWith("AUTO ")) {
      int a = command.substring(5).toInt();
      if (a == 0 || a == 1) {
        fanAuto = (byte)a;
        EEPROM.update(2, fanAuto);   // сохраняем между перезагрузками
        Serial.print("OK AUTO ");
        Serial.println(fanAuto);
      } else {
        Serial.println("ERR");
      }
    }
    else if (command == "GETAUTO") {
      Serial.print("GETAUTO ");
      Serial.println(fanAuto);
    }
    else if (command == "STATUS") {
      Serial.print("STATUS ");
      Serial.println(fanPct);
    }
    else if (command == "PING") {
      // Без ответа: GUI шлёт PING каждые 3 сек, по нему косвенно
      // определяется живая связь (мигание диода на пине 13)
      lastPing = millis();
    }
    else if (command == "STATUS2") {
      Serial.print("STATUS2 ");
      Serial.println(readRPM());
    }
    else if (command == "ON") {
      setFanPct(100);
      Serial.println("OK");
    }
    else if (command == "OFF" || command == "STOP") {
      setFanPct(0);
      Serial.println("OK");
    }
    else {
      Serial.println("ERR");
    }
  }
}
