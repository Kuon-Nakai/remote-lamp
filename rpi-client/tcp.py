# TCP uplink to remote server
import socket
import threading
import json
from typing import Any, Callable, Optional


class ControlMessage:
    def __init__(self, command: str, data: Any = None, sender: Optional[str] = None):
        self.command = command
        self.data = data
        self.sender = sender

    def to_dict(self):
        return {
            'command': self.command,
            'data': self.data,
            'sender': self.sender
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict())

    # construct from json string
    @staticmethod
    def from_json(s: str) -> 'ControlMessage':
        d = json.loads(s)
        return ControlMessage(
            command=d.get('command', ''),
            data=d.get('data'),
            sender=d.get('sender')
        )


class TCPClient:
    def __init__(self, host: str, port: int, on_message: Callable[[ControlMessage], None]):
        self.host = host
        self.port = port
        self.on_message = on_message
        self.sock = None
        self._recv_thread = None
        self._running = False

    def connect(self) -> bool:
        try:
            self.sock = socket.create_connection((self.host, self.port), timeout=10)
        except ConnectionRefusedError:
            print("Connection failed: refused by server")
            return False
        self._running = True
        self._recv_thread = threading.Thread(target=self._recv_loop, daemon=True)
        self._recv_thread.start()
        return True

    def _recv_loop(self):
        buffer = b""
        try:
            while self._running:
                try:
                    data = self.sock.recv(1024) # type: ignore
                except TimeoutError:
                    # print("timeout...")
                    continue
                if not data:
                    break
                buffer += data
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    text = line.decode(errors='ignore').strip()
                    if not text:
                        continue
                    try:
                        msg = ControlMessage.from_json(text)
                        self.on_message(msg)
                    except Exception:
                        # fallback: print raw
                        print('[tcp] Non-ControlMessage:', text)
        except Exception as e:
            print('[tcp] Rx error:', e)
        finally:
            self._running = False
            print('[tcp] Disconnected from server')

    def send(self, msg: ControlMessage):
        if not self.sock:
            raise RuntimeError('Not connected')
        line = msg.to_json() + '\n'
        self.sock.sendall(line.encode())

    def close(self):
        self._running = False
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
            self.sock.close()
            self.sock = None


#! Example usage, do NOT run unless for debugging
if __name__ == '__main__':
    def handle_message(msg: ControlMessage):
        print('[received]', msg.to_dict())

    client = TCPClient('192.168.31.242', 9000, handle_message)
    client.connect()
    import time
    # Keep running to receive messages
    try:
        while client._running:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print('Exiting...')
    finally:
        client.close()
