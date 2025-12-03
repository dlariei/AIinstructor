import asyncio
import cv2
from aiortc import RTCPeerConnection
from aiortc.contrib.signaling import TcpSocketSignaling

PI_IP       = "192.168.0.184"   # <-- set to your Pi's IP
SIGNAL_PORT = 1234


async def main():
    print(f"Connecting to Raspberry Pi WebRTC sender at {PI_IP}:{SIGNAL_PORT}...")
    signaling = TcpSocketSignaling(PI_IP, SIGNAL_PORT)
    pc = RTCPeerConnection()

    @pc.on("track")
    def on_track(track):
        print("📺 Receiving stream…")

        cv2.namedWindow("Pi Cam (Drive Mode)", cv2.WINDOW_NORMAL)
        cv2.resizeWindow("Pi Cam (Drive Mode)", 960, 540)

        async def display():
            try:
                while True:
                    frame = await track.recv()
                    img = frame.to_ndarray(format="bgr24")

                    cv2.imshow("Pi Cam (Drive Mode)", img)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break
            finally:
                cv2.destroyAllWindows()

        asyncio.ensure_future(display())

    # SDP handshake
    await signaling.connect()
    offer = await signaling.receive()
    await pc.setRemoteDescription(offer)
    answer = await pc.createAnswer()
    await pc.setLocalDescription(answer)
    await signaling.send(pc.localDescription)

    print("✅ Connected — displaying live video (press Q in window to quit)")
    try:
        await asyncio.Future()  # keep alive
    finally:
        await pc.close()


if __name__ == "__main__":
    asyncio.run(main())
