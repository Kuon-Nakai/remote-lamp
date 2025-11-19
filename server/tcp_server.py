# TCP downlink server to lamp

import socket
import threading
import json
from typing import Tuple, Any, Optional

HOST_DEFAULT = '0.0.0.0'
PORT_DEFAULT = 9000
LOG_TX = True

class ControlMessage:
    def __init__(self, command: str, data: Any = None):
        self.command = command
        self.data = data

    def to_dict(self):
        return {
            'command': self.command,
            'data': self.data
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict())

    def send(self, conn:socket.socket):
        if(LOG_TX): print(f"TCP Tx << {self.command} [{self.data}]")
        conn.sendall((self.to_json() + '\n').encode())

    @staticmethod
    def from_json(s: str) -> 'ControlMessage':
        d = json.loads(s)
        return ControlMessage(
            command=d.get('command', ''),
            data=d.get('data')
        )

def client_handler_default(conn: socket.socket, addr: Tuple[str, int]):
    print(f"[tcp_server] Connected: {addr}")
    print("[tcp_server] WARNING: Default handler for debug is used.")
    try:
        with conn:
            ControlMessage(command='WELCOME', data='remote-lamp TCP server').send(conn)
            buffer = b""
            while True:
                data = conn.recv(1024)
                if not data:
                    # client closed
                    return
                buffer += data
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    text = line.decode(errors='ignore').strip()
                    if not text:
                        continue
                    try:
                        msg = ControlMessage.from_json(text)
                        # Example: respond to PING
                        if msg.command.upper() == 'PING':
                            resp = ControlMessage(command='PONG', data=None)
                        else:
                            resp = ControlMessage(command='ECHO', data=msg.to_dict())
                    except Exception:
                        resp = ControlMessage(command='ERROR', data='Invalid message')
                    conn.sendall((resp.to_json() + '\n').encode())
    except ConnectionResetError:
        print(f"[tcp_server] Connection reset by {addr}")
    except Exception as e:
        print(f"[tcp_server] Error with {addr}: {e}")
    finally:
        print(f"[tcp_server] Disconnected: {addr}")

class TCPServer:
    def __init__(self, host: str = HOST_DEFAULT, port: int = PORT_DEFAULT):
        self.host = host
        self.port = port
        self._server_socket:socket.socket
        self._threads = []
        self._running = threading.Event() # thread-safe daemon run flag, set() to run & clear() to stop

    def start(self, handler = client_handler_default):
        print(f"[tcp_server] Opening on {self.host}:{self.port}")
        self._server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server_socket.bind((self.host, self.port))
        self._server_socket.listen()
        self._running.set()
        print(f"[tcp_server] Listening on {self.host}:{self.port}")
        # Server thread
        threading.Thread(target=self._accept_loop, args=(handler,), daemon=True).start()

    def _accept_loop(self, handler):
        try:
            while self._running.is_set():
                self._server_socket.settimeout(1.0)
                try:
                    conn, addr = self._server_socket.accept()
                except socket.timeout:
                    continue
                # Single client TCP Rx handler thread
                t = threading.Thread(target=handler if(handler is not None) else client_handler_default, args=(conn, addr), daemon=True)
                t.start()
                self._threads.append(t)
        except Exception as e:
            print(f"[tcp_server] Server error: {e}")
        finally:
            self._server_socket.close()
            print("[tcp_server] Server socket closed")

    def stop(self):
        self._running.clear()
        if self._server_socket:
            self._server_socket.close()
        for t in self._threads:
            if t.is_alive():
                t.join(timeout=1)
        print("[tcp_server] Server stopped")


if __name__ == '__main__':
    print("WARNING: This is a TCP server test")
    svr = TCPServer()
    svr.start()
    try:
        while True:
            threading.Event().wait(1)
    except KeyboardInterrupt:
        print("\n[tcp_server] KeyboardInterrupt received, stopping server...")
        svr.stop()

