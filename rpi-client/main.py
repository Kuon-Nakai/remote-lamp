from tcp import *
from lampctl import *
import time

#* Params
DEVICE_ID = "lamp_01"
SENSOR_POLL_INTERVAL = 0.2
LAMP_DELAY = 5.0

#* Flags
connected = False
lamp_cnt = 0
lamp_state = False
lamp_manual = True          # Lamp only reacts to remote control if True
lamp_override = False       # Remote control state
lamp_manual_flag = False    # 1 = New manual override to be processed
lamp_remote_trig = False    # Pending remote trigger request
mic:bool
amb:bool

def rxHandler(msg:ControlMessage):
    global lamp_manual, lamp_override, lamp_manual_flag, lamp_remote_trig, mic, amb
    print(f"Rx cmd {msg.command} [{msg.data}]")
    if(msg.command == "CMD_MODE"):     lamp_manual = msg.data == "manual"
    elif(msg.command == "ID_REQ"):     client.send(ControlMessage(command="ID", data=DEVICE_ID))
    elif(msg.command == "CMD_TRIG"):   lamp_remote_trig = True
    elif(msg.command == "CMD_SWITCH"): 
        lamp_override = True if(msg.data == "on") else (False if(msg.data == "off") else lamp_override)
        lamp_manual_flag = True
    elif(msg.command == "SYNC_REQ"):
        flags = [
            "mic_1" if mic else "mic_0",
            "amb_1" if amb else "amb_0"
        ]
        if("full" in msg.data):
            flags.append("on" if lamp_state else "off")
            flags.append("manual" if lamp_manual else "auto")
        client.send(ControlMessage(command="SYNC", data=','.join(flags)))

#* TCP Uplink connection
client = TCPClient("192.168.31.242", 9000, rxHandler)

def report_on(note:str|None = None):
    if(connected): client.send(ControlMessage("REP_ON", note))

def report_off(note:str|None = None):
    if(connected): client.send(ControlMessage("REP_OFF", note))

#* RPi client entry point
def main():
    global connected, lamp_cnt, lamp_manual_flag, lamp_manual, lamp_override, lamp_remote_trig, mic, amb
    print("Hardware init...")
    lampctl_init()
    print("Connecting to server...", end="")
    if(client.connect() == False):
        print("CONNECTION FAILED")
        print("Lamp will now function without server.")
    else:
        print("SUCCESS")
        connected = True
    
    try:
        while(True):
            mic = lampctl_readMicAmp()
            amb = lampctl_readAmbientLight()
            if(lamp_manual):
                # lamp is in manual mode
                if(lamp_manual_flag):
                    lampctl_setLamp(lamp_override)
                    lamp_state = lamp_override
                    if(lamp_override):  report_on("Manual override")
                    else:               report_off("Manual override")
                    lamp_manual_flag = False
            else:
                # auto mode
                # read sensor & turn on lamp
                if((mic and not amb) or (lamp_remote_trig)):
                    lamp_cnt = int(LAMP_DELAY / SENSOR_POLL_INTERVAL)
                    lampctl_setLamp(True)
                    report_on("Remote trigger" if lamp_remote_trig else "Sound captured")
                    lamp_state = True
                    lamp_remote_trig = False
                # lamp delay
                if(lamp_cnt > 0):
                    lamp_cnt -= 1
                    if(lamp_cnt == 0): # lamp off
                        lampctl_setLamp(False)
                        lamp_state = False
                        report_off("Timeout")


            time.sleep(SENSOR_POLL_INTERVAL)
    except KeyboardInterrupt:
        print("Exiting...")
        client.close()
        connected = False
        lampctl_deinit()
        return

if(__name__ == "__main__"):
    main()


