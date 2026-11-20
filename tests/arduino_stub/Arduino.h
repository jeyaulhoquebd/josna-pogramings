// পরীক্ষার জন্য Arduino এর নকল হেডার: জোছনা থেকে বানানো .ino ঠিকঠাক C++ কিনা কম্পাইল করে দেখতে
#pragma once
#include <cmath>
#include <string>
#include <cstdlib>
#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define LED_BUILTIN 13
#define DHT22 22
#define constrain(x, a, b) ((x) < (a) ? (a) : ((x) > (b) ? (b) : (x)))
struct String {
  std::string s;
  String() {}
  String(const char* c) : s(c) {}
  String(const std::string& c) : s(c) {}
  String(long v) : s(std::to_string(v)) {}
  String(int v) : s(std::to_string(v)) {}
  String(unsigned long v) : s(std::to_string(v)) {}
  String(double v) : s(std::to_string(v)) {}
  String(float v) : s(std::to_string(v)) {}
  String(bool v) : s(v ? "1" : "0") {}
  String operator+(const String& o) const { return String(s + o.s); }
  bool operator==(const String& o) const { return s == o.s; }
};
struct SerialT {
  void begin(long) {}
  template <class T> void print(T) {}
  void println() {}
  template <class T> void println(T) {}
};
static SerialT Serial;
inline void pinMode(int, int) {}
inline void digitalWrite(int, int) {}
inline int digitalRead(int) { return 0; }
inline int analogRead(int) { return 0; }
inline void analogWrite(int, int) {}
inline void delay(unsigned long) {}
inline void delayMicroseconds(unsigned int) {}
inline unsigned long millis() { return 0; }
inline long pulseIn(int, int, unsigned long = 1000000) { return 0; }
inline long random(long a, long) { return a; }
struct Servo { void attach(int) {} void write(int) {} };
struct DHT { DHT(int, int) {} void begin() {} float readTemperature() { return 0; } float readHumidity() { return 0; } };
