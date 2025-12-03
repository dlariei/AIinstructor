import time
from logidrivepy import LogitechController

WHEEL_RANGE_DEG = 900.0
LOOP_DT = 0.05   # 50 ms

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def main():
    ctl = LogitechController()

    ok_init = ctl.steering_initialize()
    print(f"[DBG] steering_initialize -> {ok_init}")

    try:
        ctl.set_operating_range(0, int(WHEEL_RANGE_DEG))
        print("[DBG] set_operating_range OK")
    except Exception as e:
        print("[DBG] set_operating_range failed:", e)

    is_conn = ctl.is_connected(0)
    print(f"[DBG] is_connected(0) -> {is_conn}")

    if not ok_init or not is_conn:
        print("[DBG] Init or connection failed, aborting.")
        return

    half_range = WHEEL_RANGE_DEG / 2.0

    print("\n[DBG] Starting wheel read loop. Turn the wheel left/right.")
    print("Press Ctrl+C to stop.\n")

    try:
        while True:
            try:
                ctl.logi_update()
            except Exception as e:
                print("[DBG] logi_update error:", e)

            st = ctl.get_state_engines(0)

            # Just in case: if we got a pointer-like thing
            try:
                # If st is a ctypes pointer, get contents
                if hasattr(st, "contents"):
                    st = st.contents
            except Exception:
                pass

            # Print *all* the interesting fields we might care about
            # (Some may not exist depending on how the struct is defined)
            def safe_attr(obj, name):
                return getattr(obj, name, "NA")

            lX   = safe_attr(st, "lX")
            lY   = safe_attr(st, "lY")
            lZ   = safe_attr(st, "lZ")
            lRx  = safe_attr(st, "lRx")
            lRy  = safe_attr(st, "lRy")
            lRz  = safe_attr(st, "lRz")
            rglSlider0 = safe_attr(st, "rglSlider0")  # may be tuple/array
            rglSlider1 = safe_attr(st, "rglSlider1")

            print(
                f"lX={lX}, lY={lY}, lZ={lZ}, "
                f"lRx={lRx}, lRy={lRy}, lRz={lRz}, "
                f"slider0={rglSlider0}, slider1={rglSlider1}"
            )

            time.sleep(LOOP_DT)

    except KeyboardInterrupt:
        print("\n[DBG] Stopping debug loop...")

    finally:
        ctl.steering_shutdown()
        print("[DBG] Shutdown complete.")

if __name__ == "__main__":
    main()
