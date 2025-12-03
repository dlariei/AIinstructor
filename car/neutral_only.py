# neutral_only.py
import RPi.GPIO as GPIO
import time

THROTTLE_PIN = 13

# Start with your best guess. We'll tune this:
NEUTRAL_DC = 7.5   # <-- we'll sweep this

GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)
GPIO.setup(THROTTLE_PIN, GPIO.OUT)

pwm = GPIO.PWM(THROTTLE_PIN, 50)  # 50 Hz
pwm.start(NEUTRAL_DC)

print(f"Holding neutral at {NEUTRAL_DC}% duty. Ctrl+C to exit.")
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    pass
finally:
    pwm.ChangeDutyCycle(NEUTRAL_DC)
    time.sleep(0.5)
    pwm.stop()
    GPIO.cleanup()
    print("Cleanup done.")
