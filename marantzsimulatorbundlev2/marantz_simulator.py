import socket
import threading
import time
import logging
import asyncio
import websockets
import json
from queue import Queue

# Configuration
HOST = "0.0.0.0"
TCP_PORT = 23
WEBSOCKET_PORT = 8765

# Logging setup
logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(message)s')
log_queue = Queue()

# Shared state
avr_state = {
    "PW": "PWON",
    "ZM": "ZMOFF",
    "MV": "MV40",
    "MU": "MUOFF",
    "SI": "SITV"
}

# WebSocket clients
websocket_clients = set()

# Helpers
def broadcast_log(message):
    logging.info(message)
    log_queue.put(message)

async def send_state_to_websockets():
    message = json.dumps({
        "type": "state",
        "data": {
            "PW": avr_state["PW"],
            "ZM": avr_state["ZM"],
            "MV": avr_state["MV"],
            "SI": avr_state["SI"]
        }
    })
    disconnected = set()
    for ws in websocket_clients:
        try:
            await ws.send(message)
        except:
            disconnected.add(ws)
    websocket_clients.difference_update(disconnected)

async def send_logs_to_websockets():
    while True:
        message = await asyncio.to_thread(log_queue.get)
        log_msg = json.dumps({"type": "log", "message": message})
        disconnected = set()
        for ws in websocket_clients:
            try:
                await ws.send(log_msg)
            except:
                disconnected.add(ws)
        websocket_clients.difference_update(disconnected)

def handle_avr_command(cmd: str, origin: str = "") -> str:
    cmd = cmd.strip().upper()
    if origin:
        broadcast_log(f"{origin} sent: {cmd}")

    if cmd.endswith("?"):
        key = cmd[:-1]
        return avr_state.get(key, "")
    if cmd in ["PWON", "PWSTANDBY"]:
        avr_state["PW"] = cmd
    elif cmd in ["ZMON", "ZMOFF"]:
        avr_state["ZM"] = cmd
    elif cmd.startswith("MV") and cmd[2:].isdigit():
        avr_state["MV"] = cmd
    elif cmd == "MVUP":
        val = min(98, int(avr_state["MV"][2:]) + 1)
        avr_state["MV"] = f"MV{val:02}"
    elif cmd == "MVDOWN":
        val = max(0, int(avr_state["MV"][2:]) - 1)
        avr_state["MV"] = f"MV{val:02}"
    elif cmd in ["MUON", "MUOFF"]:
        avr_state["MU"] = cmd
    elif cmd.startswith("SI"):
        avr_state["SI"] = cmd
    return avr_state.get(cmd[:2], "")

# TCP Client Handler
def tcp_client_thread(conn, addr):
    broadcast_log(f"TCP client connected: {addr}")
    try:
        while True:
            data = conn.recv(1024)
            if not data:
                break
            cmd = data.decode().strip()
            response = handle_avr_command(cmd, f"TCP {addr}")
            if response:
                conn.sendall((response + "\r").encode())
                broadcast_log(f"TCP response: {response}")
                asyncio.run(send_state_to_websockets())
    except Exception as e:
        broadcast_log(f"TCP client error: {e}")
    finally:
        conn.close()
        broadcast_log(f"TCP client disconnected: {addr}")

# TCP Server
def start_tcp_server():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind((HOST, TCP_PORT))
    s.listen(5)
    broadcast_log(f"TCP Server started on port {TCP_PORT}")
    while True:
        conn, addr = s.accept()
        threading.Thread(target=tcp_client_thread, args=(conn, addr), daemon=True).start()

# WebSocket handler
async def websocket_handler(websocket):
    websocket_clients.add(websocket)
    broadcast_log("WebSocket connected")
    await send_state_to_websockets()
    try:
        async for message in websocket:
            if message.startswith("send:"):
                cmd = message[5:].strip()
                response = handle_avr_command(cmd, "WebUI")
                await send_state_to_websockets()
                broadcast_log(f"WebUI processed: {cmd} -> {response}")
    except:
        pass
    finally:
        websocket_clients.discard(websocket)
        broadcast_log("WebSocket disconnected")

def start_websocket_server():
    async def run():
        server = await websockets.serve(websocket_handler, HOST, WEBSOCKET_PORT)
        broadcast_log(f"WebSocket Server started on port {WEBSOCKET_PORT}")
        await send_logs_to_websockets()

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(run())
    loop.run_forever()

# Main
if __name__ == "__main__":
    threading.Thread(target=start_tcp_server, daemon=True).start()
    threading.Thread(target=start_websocket_server, daemon=True).start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Shutting down.")
