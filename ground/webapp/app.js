// Basic template to wire WebRTC and MQTT. Fill in config placeholders below.

const config = {
  // --- WebRTC signaling ---
  signalingUrl: "wss://YOUR-SIGNALING-SERVER/ws", // e.g., ws://192.168.1.50:8080/ws
  iceServers: [
    { urls: "stun:stun.l.google.com:19302" },
    // { urls: "turn:YOUR_TURN_IP:3478", username: "user", credential: "pass" },
  ],
  // --- MQTT ---
  mqttUrl: "ws://YOUR-MQTT-BROKER:9001", // e.g., ws://192.168.1.60:9001
  mqttTopic: "car/telemetry", // adjust to your topic
  mqttAuth: {
    username: "YOUR_MQTT_USER",
    password: "YOUR_MQTT_TOKEN"
  }
};

const statusEl = document.getElementById("status");
const connectBtn = document.getElementById("connectBtn");
const videoEl = document.getElementById("remoteVideo");
const mqttDot = document.getElementById("mqttDot");

const speedEl = document.getElementById("speed");
const steeringEl = document.getElementById("steering");
const batteryEl = document.getElementById("battery");
const latencyEl = document.getElementById("latency");

let pc;
let mqttClient;
let lastPing = 0;

connectBtn.addEventListener("click", () => {
  connectBtn.disabled = true;
  bootstrapWebRTC();
  bootstrapMQTT();
});

function bootstrapWebRTC() {
  pc = new RTCPeerConnection({ iceServers: config.iceServers });

  pc.addEventListener("track", (event) => {
    if (event.streams && event.streams[0]) {
      videoEl.srcObject = event.streams[0];
    }
  });

  pc.addEventListener("connectionstatechange", () => {
    statusEl.textContent = pc.connectionState;
  });

  // TODO: replace with your signaling; below assumes WebSocket that relays SDP/ICE JSON
  const ws = new WebSocket(config.signalingUrl);
  ws.onopen = async () => {
    statusEl.textContent = "Signal connected";
    const offer = await pc.createOffer();
    await pc.setLocalDescription(offer);
    ws.send(JSON.stringify({ type: "offer", sdp: offer.sdp }));
  };

  ws.onmessage = async (msg) => {
    const data = JSON.parse(msg.data);
    if (data.type === "answer" && data.sdp) {
      await pc.setRemoteDescription(new RTCSessionDescription({ type: "answer", sdp: data.sdp }));
    }
    if (data.type === "ice" && data.candidate) {
      try { await pc.addIceCandidate(data.candidate); } catch (err) { console.error(err); }
    }
  };

  pc.onicecandidate = (event) => {
    if (event.candidate) {
      // send to signaling server
      // ws.send(JSON.stringify({ type: "ice", candidate: event.candidate }));
    }
  };
}

function bootstrapMQTT() {
  mqttClient = mqtt.connect(config.mqttUrl, {
    username: config.mqttAuth.username,
    password: config.mqttAuth.password,
    connectTimeout: 5000,
  });

  mqttClient.on("connect", () => {
    mqttDot.classList.add("ok");
    mqttClient.subscribe(config.mqttTopic);
    lastPing = performance.now();
  });

  mqttClient.on("reconnect", () => mqttDot.classList.remove("ok"));
  mqttClient.on("close", () => mqttDot.classList.remove("ok"));

  mqttClient.on("message", (_topic, payload) => {
    try {
      const data = JSON.parse(payload.toString());
      updateTelemetry(data);
    } catch (e) {
      console.warn("Bad telemetry payload", e);
    }
  });
}

function updateTelemetry(data) {
  if (data.speed !== undefined) speedEl.textContent = data.speed.toFixed ? `${data.speed.toFixed(1)} m/s` : data.speed;
  if (data.steering !== undefined) steeringEl.textContent = `${data.steering}`;
  if (data.battery !== undefined) batteryEl.textContent = `${data.battery}%`;
  if (data.latency_ms !== undefined) latencyEl.textContent = `${data.latency_ms} ms`;

  const now = performance.now();
  lastPing = now;
}

// Optional: simple heartbeat display
setInterval(() => {
  const age = performance.now() - lastPing;
  if (age > 5000) latencyEl.textContent = "--";
}, 2000);
