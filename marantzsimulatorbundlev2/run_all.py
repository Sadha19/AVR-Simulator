import subprocess
import threading
import http.server
import socketserver
import os
import time

# Config
UI_PORT = 7000
UI_DIR = os.path.dirname(os.path.abspath(__file__))  # serve current folder

def run_simulator():
    """Run the Marantz simulator."""
    subprocess.run(["python", "marantz_simulator.py"])

def run_http_server():
    """Run HTTP server for UI."""
    os.chdir(UI_DIR)
    handler = http.server.SimpleHTTPRequestHandler
    with socketserver.TCPServer(("10.81.0.165", UI_PORT), handler) as httpd:
        print(f"✅ HTTP server started on port {UI_PORT}")
        httpd.serve_forever()

if __name__ == "__main__":
    # Start simulator in a thread
    threading.Thread(target=run_simulator, daemon=True).start()

    # Give simulator a moment to start
    time.sleep(2)

    # Start HTTP server (main thread)
    run_http_server()
