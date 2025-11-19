# Abstraction of a remote lamp
from socket import socket
from tcp_server import ControlMessage
from data_record import CSVDataSource, RecordEntry
import threading

LOG_RX = True

class Lamp:
    conn:socket     # TCP connection
    name:str        # Display name
    connected:bool  # Connectivity
    manual:bool     # Manual mode
    override:bool   # Override state
    state:bool      # Lamp on/off
    dataSrc:CSVDataSource

    def __init__(self, conn:socket, data_source:CSVDataSource):
        self.conn = conn
        self.name = ""
        self.connected = True
        self.manual = False
        self.override = False
        self.state = False
        self.dataSrc = data_source

    def id_request(self):
        if(self.conn is None):  return None
        ControlMessage(command="ID_REQ").send(self.conn)

    def force_set(self, on:bool):
        if(self.conn is None): return
        ControlMessage(command="CMD_SWITCH", data="on" if on else "off").send(self.conn)
        ControlMessage(command="CMD_MODE", data="manual").send(self.conn)

    def auto_mode(self):
        if(self.conn is None): return
        ControlMessage(command="CMD_MODE", data="auto").send(self.conn)

    def trigger(self):
        if(self.conn is None): return
        ControlMessage(command="CMD_TRIG").send(self.conn)

    def tcp_onMsgRx_handler(self, cmd:str, data:str):
        if(LOG_RX): print(f"TCP RX >> {cmd} [{data}]")
        if(cmd == "ID"):
            self.name = data
        elif(cmd == "REP_ON"):
            self.state = True
            self.dataSrc.insert(RecordEntry(event="state_on", note=data))
        elif(cmd == "REP_OFF"):
            self.state = False
            self.dataSrc.insert(RecordEntry(event="state_off", note=data))
        # elif ...
        # todo
