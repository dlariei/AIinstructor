# AI Driving Instructor – Setup Guide

This repo has two sides:
- **PC/Laptop** (Windows): Reads the Logitech wheel + pedals and sends steering/throttle to the Pi over UDP. Can also view Pi camera via WebRTC (`ground/LaptopReceive.py`) and open the Web UI (`ground/webapp/`).
- **Raspberry Pi**: Receives UDP steering/throttle and drives the RC car via GPIO PWM (`car/picontrolserverv2.py`).

Use the single setup script to install dependencies into a local virtual environment, then run the role-specific commands below.

## 1) Clone the repo
```bash
git clone <your-capstone-repo-url>.git
cd AIinstructor
```

## 2) PC/Laptop setup (Windows, Logitech wheel connected)
```powershell
python -m pip install --upgrade pip
python setup.py pc
.\.venv\Scripts\activate
```
Notes:
- Install Logitech G Hub / wheel drivers so `logidrivepy` can see the wheel.
- If `aiortc`/`opencv-python` complain about build tools, install “Desktop development with C++” from Visual Studio Build Tools (one-time).

## 3) Raspberry Pi setup (SSH terminal on the Pi)
```bash
python3 -m pip install --upgrade pip
python3 setup.py pi
source .venv/bin/activate
```
The script will also try `sudo apt-get install python3-rpi.gpio` (safe to rerun). Make sure the servo/ESC pins match `STEER_PIN`/`THROTTLE_PIN` in `car/picontrolserverv2.py`.

## 4) Configure IPs/ports (PC ↔ Pi)
- In `ground/wheel_to_pi_steer.py`, set `PI_IP` and `PI_PORT` to the Pi’s IP/port (default 5005).
- In `car/picontrolserverv2.py`, `UDP_PORT` must match `PI_PORT`.
- In `ground/LaptopReceive.py`, set `PI_IP`/`SIGNAL_PORT` for your WebRTC signaling server (separate from UDP control).

## 5) Run the control loop
- **On Pi (SSH):**
  ```bash
  source .venv/bin/activate
  python car/picontrolserverv2.py
  ```
  Leave this running; it arms the ESC and listens for UDP steering/throttle.

- **On PC (PowerShell):**
  ```powershell
  .\.venv\Scripts\activate
  python ground\wheel_to_pi_steer.py
  ```
  Turn the wheel/press pedal; you should see steering/throttle printed and sent to the Pi.

## 6) View Pi camera (optional laptop viewer)
```powershell
.\.venv\Scripts\activate
python ground\LaptopReceive.py
```
Requires your WebRTC signaling server on the Pi (`TcpSocketSignaling` on `PI_IP:SIGNAL_PORT`). Press `q` to close the video window.

## 7) Web dashboard (static)
- Edit `ground/webapp/app.js` with your signaling URL, ICE servers, MQTT broker URL/topic, and credentials.
- Open `ground/webapp/index.html` in a browser (or serve via `python -m http.server` from `ground/webapp`).
- The UI shows connection status, telemetry, battery, and driving tips.

## File map
- `ground/wheel_to_pi_steer.py` — Logitech wheel → UDP to Pi.
- `ground/LaptopReceive.py` — WebRTC viewer for Pi camera.
- `ground/debug_wheel_axes.py` — Prints all wheel axes for calibration.
- `car/picontrolserverv2.py` — Pi UDP server driving steering/ESC with failsafe + throttle smoothing.
- `ground/webapp/` — Static Web UI.

## Quick reset
To wipe and recreate the venv:
```bash
rm -rf .venv      # or 'rmdir /s /q .venv' on Windows
python setup.py pc   # or: python setup.py pi
```

## Troubleshooting
- Wheel not detected: open Logitech G Hub, ensure wheel is assigned; replug USB; run `python ground/debug_wheel_axes.py`.
- Car not moving: check `PI_IP`, firewall, and that `UDP_PORT` matches; verify servo/ESC wiring and duty-cycle calibration in `car/picontrolserverv2.py`.
- WebRTC not connecting: confirm signaling server reachable from both ends; ICE servers correct; browser console for errors.
