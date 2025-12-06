# Abstraction of a remote lamp
from socket import socket
from tcp_server import ControlMessage
from data_record import CSVDataSource, RecordEntry
import threading
import json
from collections import deque
from typing import Optional

LOG_RX = True
LOG_ADC = False

class Lamp:
    conn:socket     # TCP connection
    name:str        # Display name
    connected:bool  # Connectivity
    manual:bool     # Manual mode
    override:bool   # Override state
    state:bool      # Lamp on/off
    dataSrc:CSVDataSource
    mic_state:bool
    amb_light:bool
    adc1q:deque[tuple[float, int]]
    adc2q:deque[tuple[float, int]]
    pwm_duty:float

    def __init__(self, conn:socket, data_source:CSVDataSource):
        self.conn = conn
        self.name = ""
        self.connected = True
        self.manual = False
        self.override = False
        self.state = False
        self.dataSrc = data_source
        self.adc1q = deque()
        self.adc2q = deque()
        self.pwm_duty = 1
        self.amb_adc_thr = 3474

    def id_request(self):
        if(self.conn is None):  return None
        ControlMessage(command="ID_REQ").send(self.conn)

    def force_set(self, on:bool):
        if(self.conn is None): return
        ControlMessage(command="CMD_SWITCH", data="on" if on else "off").send(self.conn)
        ControlMessage(command="CMD_MODE", data="manual").send(self.conn)
        ControlMessage(command="PWM_DUTY", data=f"{self.pwm_duty:.3f}").send(self.conn)
        self.sync_request(full_sync=True)

    def auto_mode(self):
        if(self.conn is None): return
        ControlMessage(command="CMD_MODE", data="auto").send(self.conn)
        ControlMessage(command="PWM_DUTY", data=f"{self.pwm_duty:.3f}").send(self.conn)
        self.sync_request(full_sync=True)

    def trigger(self):
        if(self.conn is None): return
        ControlMessage(command="CMD_TRIG").send(self.conn)
        ControlMessage(command="PWM_DUTY", data=f"{self.pwm_duty:.3f}").send(self.conn)

    def sync_request(self, full_sync:bool = False):
        if(self.conn is None): return
        ControlMessage(command="SYNC_REQ", data="full" if full_sync else None).send(self.conn)

    def set_PWM_duty(self, duty:Optional[float] = None):
        if(self.conn is None): return
        if(duty is not None): self.pwm_duty = duty
        ControlMessage(command="PWM_DUTY", data=f"{self.pwm_duty:.3f}").send(self.conn)

    def set_amb_adc_thr(self, value: int):
        if(self.conn is None): return
        ControlMessage(command="AMB_ADC_THR", data=str(value)).send(self.conn)
        self.amb_adc_thr = value

    def set_mic_adc_thr(self, value: int):
        if(self.conn is None): return
        ControlMessage(command="MIC_ADC_THR", data=str(value)).send(self.conn)
        self.mic_adc_thr = value

    def tcp_onMsgRx_handler(self, cmd:str, data):
        if(LOG_RX and ((not cmd.startswith("ADC_DATA_")) or LOG_ADC)): print(f"TCP RX >> {cmd} [{data}]")
        if(cmd == "ID"):
            self.name = data
            self.sync_request(full_sync=True)
            self.set_PWM_duty()
        elif(cmd == "REP_ON"):
            self.state = True
            self.dataSrc.insert(RecordEntry(event="state_on", note=data))
        elif(cmd == "REP_OFF"):
            self.state = False
            self.dataSrc.insert(RecordEntry(event="state_off", note=data))
        elif(cmd == "SYNC"):
            words = data.strip('\n').split(',')
            if('on'     in words):  self.state = True
            elif('off'  in words):  self.state = False
            if('manual' in words):  self.manual = True
            elif('auto' in words):  self.manual = False
            if('mic_0'  in words):  self.mic_state = False
            elif('mic_1'in words):  self.mic_state = True
            if('amb_0'  in words):  self.amb_light = False
            elif('amb_1'in words):  self.amb_light = True
        elif(cmd == "ADC_DATA_1"):
            # data:list[tuple[float, int]]
            self.adc1q.extend(data)
        elif(cmd == "ADC_DATA_2"):
            # data:list[tuple[float, int]]
            self.adc2q.extend(data)

