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

# Throttle shaping
MAX_THROTTLE_SCALE = 0.25   # full pedal = 25% of ESC range
THROTTLE_DEADZONE  = 0.30   # 30% pedal before anything happens

# Low-pass filter on throttle
THROTTLE_ALPHA = 0.85       # higher = smoother / slower (0.8-0.9 is good)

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
    t is filtered throttle command in [0,1].
    - Below THROTTLE_DEADZONE: stay at NEUTRAL.
    - Above: gently ramp up using MAX_THROTTLE_SCALE.
    """
    t = clamp(t, 0.0, 1.0)

    # Deadzone: ignore small values/noise
    if t < THROTTLE_DEADZONE:
        return NEUTRAL_DC

    # Re-normalize from [DEADZONE, 1.0] -> [0, 1]
    t_norm = (t - THROTTLE_DEADZONE) / (1.0 - THROTTLE_DEADZONE)
    t_norm = clamp(t_norm, 0.0, 1.0)

    # Apply scaling so full pedal still gentle
    scaled_t = t_norm * MAX_THROTTLE_SCALE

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

# Arm ESC
pwm_steer.start(CENTER_DC)
pwm_throt.start(NEUTRAL_DC)
time.sleep(2)

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((UDP_IP, UDP_PORT))
sock.settimeout(TIMEOUT_SEC)

print("[PI] >>> RC drive server with failsafe + low-pass throttle <<<")
print(f"[PI] MAX_THROTTLE_SCALE={MAX_THROTTLE_SCALE}, DEADZONE={THROTTLE_DEADZONE}, ALPHA={THROTTLE_ALPHA}")

# =============================
#  MAIN LOOP
# =============================

last_packet_time = time.time()
filtered_t = 0.0   # filtered throttle command (0..1)

try:
    while True:
        try:
            data, addr = sock.recvfrom(1024)
            last_packet_time = time.time()

            msg = data.decode().strip()
            parts = msg.split()

            s_val = None
            t_raw = None   # raw T from PC

            for p in parts:
                if p.startswith("S:"):
                    try:
                        s_val = float(p[2:])
                    except:
                        pass
                elif p.startswith("T:"):
                    try:
                        t_raw = float(p[2:])
                    except:
                        pass

            if s_val is not None:
                pwm_steer.ChangeDutyCycle(steering_to_duty(s_val))

            if t_raw is not None:
                # Clamp raw T to [0,1]
                t_raw = clamp(t_raw, 0.0, 1.0)

                # Low-pass filter:
                # filtered_t_new = alpha * old + (1 - alpha) * raw
                filtered_t = THROTTLE_ALPHA * filtered_t + (1.0 - THROTTLE_ALPHA) * t_raw

                duty = throttle_to_duty(filtered_t)
                pwm_throt.ChangeDutyCycle(duty)

                # Debug if you want:
                # print(f"[PI] T_raw={t_raw:.3f}, T_filt={filtered_t:.3f}, duty={duty:.2f}%")

        except socket.timeout:
            # WATCHDOG: no packet for TIMEOUT_SEC
            print("[PI] Signal Lost! Stopping car...")
            filtered_t = 0.0  # reset filter so we don't creep
            pwm_throt.ChangeDutyCycle(NEUTRAL_DC)
            pwm_steer.ChangeDutyCycle(CENTER_DC)

except KeyboardInterrupt:
    print("\n[PI] Shutting down...")

finally:
    # Safe shutdown
    filtered_t = 0.0
    pwm_steer.ChangeDutyCycle(CENTER_DC)
    pwm_throt.ChangeDutyCycle(NEUTRAL_DC)
    time.sleep(0.5)
    pwm_steer.stop()
    pwm_throt.stop()
    GPIO.cleanup()
    sock.close()
