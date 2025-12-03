import time
import socket
from logidrivepy import LogitechController

WHEEL_RANGE_DEG     = 900.0
LOOP_DT             = 0.02
EFFECTIVE_RANGE_DEG = 180.0

PI_IP   = "192.168.0.184"
PI_PORT = 5005

# steering clamp range you observed
X_MIN = -15000.0
X_MAX =  11000.0

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

LEFT_DC   = 6.1
CENTER_DC = 7.5
RIGHT_DC  = 8.7

#old values while bugging but we now realized we get 6V out of buck
#LEFT_DC   = 6.3
#CENTER_DC = 7.4
#RIGHT_DC  = 8.5

def steering_to_duty_pc(s):
    s = clamp(s, -1.0, 1.0)
    if s < 0:
        return CENTER_DC + s * (CENTER_DC - LEFT_DC)
    else:
        return CENTER_DC + s * (RIGHT_DC - CENTER_DC)

def gas_from_ly(ly):
    """
    ly: 32767 (released) -> -32768 (full pressed)
    Returns gas g in [0,1].
    """
    ly = float(ly)
    g = (32767.0 - ly) / 65535.0
    return clamp(g, 0.0, 1.0)

def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    ctl = LogitechController()
    ok_init = ctl.steering_initialize()
    print(f"[PC] steering_initialize -> {ok_init}")

    try:
        ctl.set_operating_range(0, int(WHEEL_RANGE_DEG))
        print("[PC] set_operating_range OK")
    except Exception as e:
        print("[PC] set_operating_range failed:", e)

    is_conn = ctl.is_connected(0)
    print(f"[PC] is_connected(0) -> {is_conn}")

    if not ok_init or not is_conn:
        print("[PC] Init or connection failed, aborting.")
        ctl.steering_shutdown()
        return

    print("[PC] Wheel+Gas -> Pi bridge running.")
    print(f"[PC] Sending to {PI_IP}:{PI_PORT}")
    print("Press Ctrl+C to quit.\n")

    half_range = WHEEL_RANGE_DEG / 2.0
    center_offset = 0.0
    s_prev = 0.0
    SMOOTH = 0.2  # 0=no smoothing, closer to 1 = more smoothing

    try:
        while True:
            try:
                ctl.logi_update()
            except Exception as e:
                print("[PC] logi_update error:", e)

            st = ctl.get_state_engines(0)
            try:
                if hasattr(st, "contents"):
                    st = st.contents
            except Exception:
                pass

            # ----- STEERING -----
            x = getattr(st, "lX", 0)
            x = clamp(x, X_MIN, X_MAX)

            # Consistent scaling; small input noise is handled by deadzone
            cur_deg = (x / 32767.0) * half_range
            cur_deg += center_offset

            DEADZONE_DEG = 5.0
            if abs(cur_deg) < DEADZONE_DEG:
                cur_deg = 0.0

            s_raw = cur_deg / EFFECTIVE_RANGE_DEG
            s_raw = clamp(s_raw, -1.0, 1.0)

            # Smooth tiny flickers and add small hysteresis to zero
            s = s_prev * SMOOTH + s_raw * (1.0 - SMOOTH)
            if abs(s) < 0.02:
                s = 0.0
            s_prev = s
            duty_est = steering_to_duty_pc(s)

            # ----- GAS PEDAL (LY) -----
            ly_raw = getattr(st, "lY", 32767)
            gas = gas_from_ly(ly_raw)  # 0..1

            # Small deadzone, so tiny touches don't move the car
            if gas < 0.05:
                gas = 0.0

            # For now, T is just gas (forward only, no reverse)
            t = gas  # 0..1

            msg = f"S:{s:.3f} T:{t:.3f}"
            try:
                sock.sendto(msg.encode(), (PI_IP, PI_PORT))
            except Exception as e:
                print("[PC] UDP send error:", e)

            print(
                f"[PC] steer x={int(x):6d}, deg={cur_deg:7.2f}, s={s:6.3f}, duty={duty_est:5.2f}% "
                f"| ly_raw={int(ly_raw):7d} -> gas={gas:.2f}, T={t:.3f}"
            )

            time.sleep(LOOP_DT)

    except KeyboardInterrupt:
        print("\n[PC] Stopping bridge...")

    finally:
        sock.close()
        ctl.steering_shutdown()
        print("[PC] Shutdown complete.")

if __name__ == "__main__":
    main()
