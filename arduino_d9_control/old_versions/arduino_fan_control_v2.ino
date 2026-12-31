/*
 * Arduino Fan Control with Dual PWM and Tachometer
 * 
 * Pins:
 *   D9  - MOSFET Gate (IRF520N) for power control
 *   D10 - Blue wire (PWM control input if fan supports it)
 *   D2  - Yellow wire (Tachometer - speed feedback)
 * 
 * Protocol:
 *   Commands: ON, OFF, SET <value> (50-255), STATUS, STOP, RPM
 *   Response: OK, ERR, STATUS <value>, RPM <value>
 * 
 * Hardware:
 *   - Fan with 4 wires: Red(+12V), Black(GND), Yellow(Tach), Blue(PWM)
 *   - Optional: IRF520N MOSFET for high power fans
 */

const int MOSFET_PIN = 9;   // D9 - MOSFET Gate
const int PWM_FAN_PIN = 10; // D10 - Blue wire (PWM control)
const int TACH_PIN = 2;     // D2 - Yellow wire (Tachometer)

const int MIN_VALUE = 50;   // Минимальное значение для плавного вращения
const int DEFAULT_VALUE = 50; // Значение по умолчанию

int currentValue = DEFAULT_VALUE; // Текущее значение PWM

// Тахометр variables
volatile unsigned long tachCount = 0;
unsigned long lastTachRead = 0;

void tachISR() {
  tachCount++;
}

void setup() {
  pinMode(MOSFET_PIN, OUTPUT);
  pinMode(PWM_FAN_PIN, OUTPUT);
  
  // Настроить тахометр
  pinMode(TACH_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(TACH_PIN), tachISR, RISING);
  
  Serial.begin(9600);
  
  // Set PWM frequency for both pins
  // D9 and D10 use Timer1 and Timer2 respectively
  TCCR1B = (TCCR1B & 0b11111000) | 0x01;  // ~1 kHz for D9
  TCCR2B = (TCCR2B & 0b11111000) | 0x01;  // ~1 kHz for D10
  
  // Установить значение по умолчанию на оба пина
  analogWrite(MOSFET_PIN, currentValue);
  analogWrite(PWM_FAN_PIN, currentValue);
  
  Serial.println("READY");
}

void loop() {
  // Отправлять "OK" каждую секунду для heartbeat
  static unsigned long lastHeartbeat = 0;
  if (millis() - lastHeartbeat >= 1000) {
    lastHeartbeat = millis();
    Serial.println("OK");
  }
  
  // Отправлять RPM каждые 2 секунды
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
      analogWrite(MOSFET_PIN, currentValue);
      analogWrite(PWM_FAN_PIN, currentValue);
      Serial.println("OK");
    } 
    else if (command == "OFF") {
      currentValue = 0;
      analogWrite(MOSFET_PIN, currentValue);
      analogWrite(PWM_FAN_PIN, currentValue);
      Serial.println("OK");
    } 
    else if (command.startsWith("SET ")) {
      int newValue = command.substring(4).toInt();
      
      // Проверить что значение >= MIN_VALUE (50)
      if (newValue >= MIN_VALUE && newValue <= 255) {
        currentValue = newValue;
        analogWrite(MOSFET_PIN, currentValue);
        analogWrite(PWM_FAN_PIN, currentValue);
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
      analogWrite(MOSFET_PIN, currentValue);
      analogWrite(PWM_FAN_PIN, currentValue);
      Serial.println("OK");
    } 
    else {
      Serial.println("ERR");
    }
  }
}