from socket import socket
from os import _exit
import app
import tcp_server
from data_record import CSVDataSource
from lamp import Lamp
from datetime import datetime

lamps:dict[socket, Lamp] = {} # All connected lamps

#! Debug data source:
data_src = CSVDataSource("data/" + datetime.now().strftime("%Y-%m-%d_%H-%M") + ".csv")
#* Release data source:
# data_src = CSVDataSource("data/records.csv")

# On client connected:
def tcp_client_handler(conn:socket, addr:str):
    print(f"[tcp_server] Connected: {addr}")
    try:
        with conn:
            if(conn in lamps.keys()): # Lamp already exists
                lamps[conn].connected = True
            else: # New lamp
                lamps[conn] = Lamp(conn, data_source=data_src)
            lamp = lamps[conn]
            if(len(lamp.name) == 0):
                lamp.id_request() # Request lamp name if not known
            buffer = b""

            # Rx loop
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
                        msg = tcp_server.ControlMessage.from_json(text)
                        # Responses to Rx messages
                        if msg.command.upper() == 'PING':
                            resp = tcp_server.ControlMessage(command='PONG', data=None)
                        else:
                            resp = tcp_server.ControlMessage(command='ECHO', data=msg.to_dict())
                    except Exception:
                        resp = tcp_server.ControlMessage(command='ERROR', data='Invalid message')
                    conn.sendall((resp.to_json() + '\n').encode())
    except ConnectionResetError:
        print(f"[tcp_server] Connection reset by {addr}")
    except Exception as e:
        print(f"[tcp_server] Error with {addr}: {e}")
    finally:
        lamp.connected = False
        print(f"[tcp_server] Disconnected: {addr}")

def main(addr: str|None = None):
    print("---- REMOTE LAMP SERVER ----")
    tcp_svr = tcp_server.TCPServer(host=addr if addr is not None else "0.0.0.0") # defaults: open to all interfaces, port = 9000
    try:
        print("[ 1/ 2] Starting TCP server")
        tcp_svr.start(tcp_client_handler)
    except Exception as e:
        print("TCP server start failed with exception:\n" + str(e))
        
    print("[ 2/ 2] Starting Flask web server")
    app.run(host=addr if addr is not None else "0.0.0.0") # Flask defaults: open to all interfaces, port = 5000

    # Flask takes over execution from here
    print("Flask server quit, exiting...")

if __name__ == "__main__":
    main()
