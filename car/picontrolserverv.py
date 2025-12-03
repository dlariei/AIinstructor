import socket
import RPi.GPIO as GPIO
import time

# =============================
#  CONFIG
# =============================
STEER_PIN    = 18
THROTTLE_PIN = 13

# Calibration
LEFT_DC    = 6.3
CENTER_DC  = 7.4
RIGHT_DC   = 8.5

NEUTRAL_DC = 7.5
FWD_MAX_DC = 9.0  # Safe max speed limit

# SCALING:
# MAX_THROTTLE_SCALE = how much of ESC range we use at full pedal (0..1)
# THROTTLE_DEADZONE = how far you must press before any movement
MAX_THROTTLE_SCALE = 0.25   # was 0.4; now gentler
THROTTLE_DEADZONE  = 0.30   # 30% pedal before car moves

UDP_IP   = ""
UDP_PORT = 5005
TIMEOUT_SEC = 0.5  # Stop car if no signal for 0.5 seconds

# =============================
#  HELPERS
# =============================

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def steering_to_duty(s):
    s = clamp(s, -1.0, 1.0)
    if s < 0:
        return CENTER_DC + s * (CENTER_DC - LEFT_DC)
    else:
        return CENTER_DC + s * (RIGHT_DC - CENTER_DC)

def throttle_to_duty(t):
    """
    t is 0.0 to 1.0 from controller (gas only).
    - Below THROTTLE_DEADZONE: stay at NEUTRAL (no movement).
    - From THROTTLE_DEADZONE to 1.0: gently ramp using MAX_THROTTLE_SCALE.
    """
    t = clamp(t, 0.0, 1.0)

    # Deadzone: ignore small pedal presses / noise
    if t < THROTTLE_DEADZONE:
        return NEUTRAL_DC

    # Now re-normalize from [DEADZONE, 1.0] -> [0, 1]
    t_norm = (t - THROTTLE_DEADZONE) / (1.0 - THROTTLE_DEADZONE)
    t_norm = clamp(t_norm, 0.0, 1.0)

    # Apply scaling so full pedal is still soft
    scaled_t = t_norm * MAX_THROTTLE_SCALE

    # Map scaled input to duty cycle
    return NEUTRAL_DC + scaled_t * (FWD_MAX_DC - NEUTRAL_DC)

# =============================
#  SETUP
# =============================
GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)
GPIO.setup(STEER_PIN, GPIO.OUT)
GPIO.setup(THROTTLE_PIN, GPIO.OUT)

pwm_steer = GPIO.PWM(STEER_PIN, 50)
pwm_throt = GPIO.PWM(THROTTLE_PIN, 50)

# 1. ARM THE ESC (CRITICAL SAFETY STEP)
pwm_steer.start(CENTER_DC)
pwm_throt.start(NEUTRAL_DC)
time.sleep(2)  # Give ESC time to hear Neutral and arm

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((UDP_IP, UDP_PORT))
sock.settimeout(TIMEOUT_SEC)  # <--- ENABLE NON-BLOCKING

print("[PI] >>> RC drive server with failsafe + deadzone throttle <<<")
print(f"[PI] MAX_THROTTLE_SCALE={MAX_THROTTLE_SCALE}, THROTTLE_DEADZONE={THROTTLE_DEADZONE}")

# =============================
#  MAIN LOOP
# =============================

last_packet_time = time.time()

try:
    while True:
        try:
            data, addr = sock.recvfrom(1024)
            last_packet_time = time.time()  # Update watchdog timer

            msg = data.decode().strip()
            parts = msg.split()

            s_val = None
            t_val = None

            for p in parts:
                if p.startswith("S:"):
                    try:
                        s_val = float(p[2:])
                    except:
                        pass
                elif p.startswith("T:"):
                    try:
                        t_val = float(p[2:])
                    except:
                        pass

            if s_val is not None:
                pwm_steer.ChangeDutyCycle(steering_to_duty(s_val))

            if t_val is not None:
                pwm_throt.ChangeDutyCycle(throttle_to_duty(t_val))

        except socket.timeout:
            # === WATCHDOG TRIGGERED ===
            # No data received for TIMEOUT_SEC. Stop the car.
            print("[PI] Signal Lost! Stopping car...")
            pwm_throt.ChangeDutyCycle(NEUTRAL_DC)
            pwm_steer.ChangeDutyCycle(CENTER_DC)

except KeyboardInterrupt:
    print("\n[PI] Shutting down...")

finally:
    pwm_steer.ChangeDutyCycle(CENTER_DC)
    pwm_throt.ChangeDutyCycle(NEUTRAL_DC)
    time.sleep(0.5)
    pwm_steer.stop()
    pwm_throt.stop()
    GPIO.cleanup()
    sock.close()
