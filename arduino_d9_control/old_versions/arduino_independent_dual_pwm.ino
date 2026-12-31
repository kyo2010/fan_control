/*
 * Arduino Independent Dual PWM Fan Control
 * 
 * Pins:
 *   D9  - MOSFET Gate (IRF520N) - can control power
 *   D10 - Blue wire (PWM control input) - direct fan control
 *   D2  - Yellow wire (Tachometer) - speed feedback
 * 
 * Protocol:
 *   Commands: 
 *     SET9 <value>  - Set D9 (MOSFET) value (0-255)
 *     SET10 <value> - Set D10 (Blue wire) value (0-255)
 *     STATUS        - Get both values
 *     RPM           - Get fan speed
 *     ON/OFF        - Control both pins
 *     STOP          - Emergency stop (both to 0)
 * 
 * Response: OK, ERR, STATUS <d9>,<d10>, RPM <value>
 */

const int MOSFET_PIN = 9;   // D9 - MOSFET Gate
const int PWM_FAN_PIN = 10; // D10 - Blue wire (PWM control)
const int TACH_PIN = 2;     // D2 - Yellow wire (Tachometer)

int d9Value = 0;   // Значение для D9 (MOSFET)
int d10Value = 50; // Значение для D10 (синий провод) - по умолчанию 50

// Тахометр variables
volatile unsigned long tachCount = 0;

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
  TCCR1B = (TCCR1B & 0b11111000) | 0x01;  // ~1 kHz for D9
  TCCR2B = (TCCR2B & 0b11111000) | 0x01;  // ~1 kHz for D10
  
  // Установить начальные значения
  analogWrite(MOSFET_PIN, d9Value);
  analogWrite(PWM_FAN_PIN, d10Value);
  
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
    
    unsigned long rpm = (tachCount * 30);
    tachCount = 0;
    
    Serial.print("RPM: ");
    Serial.println(rpm);
  }
  
  if (Serial.available() > 0) {
    String command = Serial.readStringUntil('\n');
    command.trim();
    command.toUpperCase();
    
    if (command.startsWith("SET9 ")) {
      int newValue = command.substring(5).toInt();
      if (newValue >= 0 && newValue <= 255) {
        d9Value = newValue;
        analogWrite(MOSFET_PIN, d9Value);
        Serial.println("OK");
      } else {
        Serial.println("ERR");
      }
    }
    else if (command.startsWith("SET10 ")) {
      int newValue = command.substring(6).toInt();
      if (newValue >= 0 && newValue <= 255) {
        d10Value = newValue;
        analogWrite(PWM_FAN_PIN, d10Value);
        Serial.println("OK");
      } else {
        Serial.println("ERR");
      }
    }
    else if (command == "STATUS") {
      Serial.print("STATUS ");
      Serial.print(d9Value);
      Serial.print(",");
      Serial.println(d10Value);
    } 
    else if (command == "RPM" || command == "SPEED") {
      unsigned long rpm = (tachCount * 30);
      tachCount = 0;
      Serial.print("RPM ");
      Serial.println(rpm);
    }
    else if (command == "ON") {
      d9Value = 255;
      d10Value = 255;
      analogWrite(MOSFET_PIN, d9Value);
      analogWrite(PWM_FAN_PIN, d10Value);
      Serial.println("OK");
    } 
    else if (command == "OFF") {
      d9Value = 0;
      d10Value = 0;
      analogWrite(MOSFET_PIN, d9Value);
      analogWrite(PWM_FAN_PIN, d10Value);
      Serial.println("OK");
    } 
    else if (command == "STOP") {
      d9Value = 0;
      d10Value = 0;
      analogWrite(MOSFET_PIN, d9Value);
      analogWrite(PWM_FAN_PIN, d10Value);
      Serial.println("OK");
    } 
    else {
      Serial.println("ERR");
    }
  }
}