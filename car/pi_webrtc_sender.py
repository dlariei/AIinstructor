import asyncio
import cv2
import time
import glob
import subprocess
from aiortc import RTCPeerConnection, RTCConfiguration, RTCIceServer, MediaStreamTrack
from aiortc.contrib.signaling import TcpSocketSignaling
from av import VideoFrame

# ---------------------------------------
# Locate Logitech BRIO (/dev/videoX)
# ---------------------------------------
def find_brio():
    devices = sorted(glob.glob("/dev/video*"))
    print("🔍 Scanning for camera devices…")

    for dev in devices:
        try:
            info = subprocess.check_output(
                ["v4l2-ctl", "-d", dev, "--info"],
                stderr=subprocess.STDOUT
            ).decode().lower()

            print(f" • {dev}: {info.strip()}")

            if ("brio" in info or "logitech" in info or "c920" in info):
                print(f"✅ BRIO detected at {dev}")
                return int(dev.replace("/dev/video", ""))
        except Exception as e:
            print(f"   (v4l2-ctl failed on {dev}: {e})")

    print("❌ No BRIO found — defaulting to /dev/video0")
    return 0


# ---------------------------------------
# USB Camera Track (WebRTC video source)
# ---------------------------------------
class USBCameraTrack(MediaStreamTrack):
    kind = "video"

    def __init__(self, width=1280, height=720, fps=30):
        super().__init__()
        self.device_index = find_brio()

        self.cap = cv2.VideoCapture(self.device_index)

        # MJPEG for speed on Pi
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))

        # Resolution + FPS
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.cap.set(cv2.CAP_PROP_FPS, fps)

        ok, _ = self.cap.read()
        print(f"📷 Camera open={ok} at /dev/video{self.device_index}")

    async def recv(self):
        pts, time_base = await self.next_timestamp()
        ret, frame = self.cap.read()

        if not ret:
            # If camera fails, yield black frame instead of crashing
            black = VideoFrame.from_ndarray(
                (0 * frame) if frame is not None else
                (0 * (255 * (480, 640, 3))),
                format="bgr24"
            )
            black.pts = pts
            black.time_base = time_base
            return black

        # Optional: timestamp overlay (debug latency)
        cv2.putText(
            frame,
            time.strftime("%H:%M:%S"),
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 0),
            2,
        )

        video_frame = VideoFrame.from_ndarray(frame, format="bgr24")
        video_frame.pts = pts
        video_frame.time_base = time_base
        return video_frame


# ---------------------------------------
# Main WebRTC sender
# ---------------------------------------
async def main():
    print("🚀 Starting WebRTC Pi → Laptop stream…")

    pc = RTCPeerConnection(
        RTCConfiguration(
            iceServers=[
                RTCIceServer(urls=["stun:stun.l.google.com:19302"])
            ]
        )
    )

    # Listen for TCP signaling from laptop on port 1234
    signaling = TcpSocketSignaling("0.0.0.0", 1234)

    track = USBCameraTrack(width=1280, height=720, fps=30)
    sender = pc.addTrack(track)

    # Prefer H.264 if available
    @pc.on("negotiationneeded")
    async def on_negotiationneeded():
        from aiortc import RTCRtpSender
        capabilities = RTCRtpSender.getCapabilities("video")
        h264_formats = [
            c for c in capabilities.codecs if c.mimeType == "video/H264"
        ]
        if h264_formats:
            print("🎥 Preferring H.264 codec")
            await sender.setCodecPreferences(h264_formats)

    await signaling.connect()

    # Pi acts as offerer
    offer = await pc.createOffer()
    await pc.setLocalDescription(offer)
    await signaling.send(pc.localDescription)
    print("📡 Offer sent; waiting for answer from laptop…")

    answer = await signaling.receive()
    await pc.setRemoteDescription(answer)
    print("✅ WebRTC pipeline active — streaming now!")

    try:
        while True:
            await asyncio.sleep(1)
    finally:
        print("🧹 Closing peer connection")
        await pc.close()


if __name__ == "__main__":
    asyncio.run(main())
