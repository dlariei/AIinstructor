# sweep_neutral.py
import RPi.GPIO as GPIO
import time

THROTTLE_PIN = 13

GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)
GPIO.setup(THROTTLE_PIN, GPIO.OUT)

pwm = GPIO.PWM(THROTTLE_PIN, 50)
pwm.start(0)

def set_dc(dc):
    print(f"Trying NEUTRAL_DC = {dc:.2f}%")
    pwm.ChangeDutyCycle(dc)
    time.sleep(3)  # watch the motor for a few seconds

try:
    # Sweep around your current guess, e.g. 7.1–7.9
    for dc in [7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 7.8, 7.9]:
        set_dc(dc)

    print("Pick the DC where the motor is most still and note it down.")

    # Hold the one you liked most here manually:
    best_dc = 7.35  # <-- replace after testing
    print(f"Holding best neutral at {best_dc:.2f}%")
    pwm.ChangeDutyCycle(best_dc)
    while True:
        time.sleep(1)

except KeyboardInterrupt:
    pass
finally:
    pwm.ChangeDutyCycle(0)
    time.sleep(0.5)
    pwm.stop()
    GPIO.cleanup()
    print("Cleanup done.")
