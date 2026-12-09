// Generates fictional sensor readings on the serial console.
#include <Arduino.h>

void setup() {
  Serial.begin(115200);
  pinMode(15, INPUT_PULLUP);
  pinMode(2, OUTPUT);
}

void loop() {
  const bool exception = digitalRead(15) == LOW;
  digitalWrite(2, exception ? HIGH : LOW);
  Serial.printf("{\"scenario\":\"synthetic\",\"value\":%d,\"humidity\":42}\n", exception ? 90 : 50);
  delay(2000);
}
