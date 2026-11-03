#include <Arduino.h>

const uint8_t TEST_PINS[] = {10, 11, 13};

void setLevels(bool high) {
  for (uint8_t i = 0; i < sizeof(TEST_PINS); ++i)
    digitalWrite(TEST_PINS[i], high ? HIGH : LOW);
  Serial.println(high ? F("TENSAO HIGH: D10 D11 D13. FPGA DESCONECTADA!")
                      : F("TENSAO LOW: D10 D11 D13. FPGA DESCONECTADA!"));
}

void setup() {
  pinMode(12, INPUT);
  digitalWrite(12, LOW);
  for (uint8_t i = 0; i < sizeof(TEST_PINS); ++i) {
    digitalWrite(TEST_PINS[i], HIGH);
    pinMode(TEST_PINS[i], OUTPUT);
  }
  Serial.begin(115200);
  setLevels(true);
}

void loop() {
  while (Serial.available()) {
    int command = Serial.read();
    if (command == '0') setLevels(false);
    else if (command == '1') setLevels(true);
  }
}
