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
lamp_manual = True          # Lamp only reacts to remote control if True
lamp_override = False       # Remote control state
lamp_remote_trig = False    # Pending remote trigger request

def rxHandler(msg:ControlMessage):
    global lamp_manual, lamp_override
    if(msg.command == "CMD_MODE"):     lamp_manual = msg.data == "manual"
    elif(msg.command == "CMD_SWITCH"): lamp_override = True if(msg.data == "on") else (False if(msg.data == "off") else lamp_override)
    elif(msg.command == "CMD_TRIG"):   lamp_remote_trig = True
    elif(msg.command == "ID_REQ"):     client.send(ControlMessage(command="ID", data=DEVICE_ID))

#* TCP Uplink connection
client = TCPClient("192.168.31.242", 9000, rxHandler)

def report_on(note:str|None = None):
    if(connected): client.send(ControlMessage("REP_ON", note))

def report_off(note:str|None = None):
    if(connected): client.send(ControlMessage("REP_OFF", note))

#* RPi client entry point
def main():
    global connected, lamp_cnt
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
            # read sensor & turn on lamp
            if(lampctl_readMicAmp() and not lampctl_readAmbientLight()):
                lamp_cnt = int(LAMP_DELAY / SENSOR_POLL_INTERVAL)
                lampctl_setLamp(True)
                report_on("Sound captured")
            # lamp delay
            if(lamp_cnt > 0):
                lamp_cnt -= 1
                if(lamp_cnt == 0): # lamp off
                    lampctl_setLamp(False)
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


