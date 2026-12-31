/*
 * Arduino D9 PWM Control with Tachometer Support
 * 
 * Protocol:
 *   Commands: ON, OFF, SET <value> (50-255), STATUS, STOP, RPM
 *   Response: OK, ERR, STATUS <value>, RPM <value>
 * 
 * Hardware: 
 *   D9 -> MOSFET Gate (IRF520N) -> Fan
 *   D2 -> Tachometer (yellow wire from fan)
 * 
 * Features:
 *   - Heartbeat: отправляет "OK" каждую секунду
 *   - Min value: 50 (для плавного вращения кулера)
 *   - Default: 50 при старте
 *   - Хранит текущее значение
 *   - Tachometer support (опционально)
 */

const int PWM_PIN = 9;
const int TACH_PIN = 2;  // Жёлтый провод тахометра (опционально)
const int MIN_VALUE = 50;  // Минимальное значение для плавного вращения
const int DEFAULT_VALUE = 50;  // Значение по умолчанию

int currentValue = DEFAULT_VALUE;  // Текущее значение PWM

// Тахометр variables
volatile unsigned long tachCount = 0;
unsigned long lastTachRead = 0;

void tachISR() {
  tachCount++;
}

void setup() {
  pinMode(PWM_PIN, OUTPUT);
  
  // Настроить тахометр (опционально)
  pinMode(TACH_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(TACH_PIN), tachISR, RISING);
  
  Serial.begin(9600);
  
  // Set PWM frequency
  TCCR1B = (TCCR1B & 0b11111000) | 0x01;
  
  // Установить значение по умолчанию
  analogWrite(PWM_PIN, currentValue);
  
  Serial.println("READY");
}

void loop() {
  // Отправлять "OK" каждую секунду для heartbeat
  static unsigned long lastHeartbeat = 0;
  if (millis() - lastHeartbeat >= 1000) {
    lastHeartbeat = millis();
    Serial.println("OK");
  }
  
  // Отправлять RPM каждые 2 секунды (если тахометр подключен)
  static unsigned long lastRPM = 0;
  if (millis() - lastRPM >= 2000) {
    lastRPM = millis();
    
    // Рассчитать RPM (для 2-полюсного кулера: RPM = (count * 60) / 2)
    unsigned long rpm = (tachCount * 30);
    tachCount = 0;
    
    Serial.print("RPM: ");
    Serial.println(rpm);
  }
  
  if (Serial.available() > 0) {
    String command = Serial.readStringUntil('\n');
    command.trim();
    command.toUpperCase();
    
    if (command == "ON") {
      currentValue = 255;
      analogWrite(PWM_PIN, currentValue);
      Serial.println("OK");
    } 
    else if (command == "OFF") {
      currentValue = 0;
      analogWrite(PWM_PIN, currentValue);
      Serial.println("OK");
    } 
    else if (command.startsWith("SET ")) {
      int newValue = command.substring(4).toInt();
      
      // Проверить что значение >= MIN_VALUE (50)
      if (newValue >= MIN_VALUE && newValue <= 255) {
        currentValue = newValue;
        analogWrite(PWM_PIN, currentValue);
        Serial.println("OK");
      } else {
        Serial.println("ERR");
      }
    } 
    else if (command == "STATUS") {
      Serial.print("STATUS ");
      Serial.println(currentValue);
    } 
    else if (command == "RPM" || command == "SPEED") {
      unsigned long rpm = (tachCount * 30);
      tachCount = 0;
      Serial.print("RPM ");
      Serial.println(rpm);
    }
    else if (command == "STOP") {
      currentValue = 0;
      analogWrite(PWM_PIN, currentValue);
      Serial.println("OK");
    } 
    else {
      Serial.println("ERR");
    }
  }
}