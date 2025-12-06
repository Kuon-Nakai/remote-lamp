from tcp import *
import lampctl
import time
import argparse

#* Params
DEVICE_ID = "lamp_01"
SENSOR_POLL_INTERVAL = 0.2
LAMP_DELAY = 5.0

DUTY_CYCLE = 0.005

#* Flags
connected = False
lamp_cnt = 0
lamp_state = False
lamp_manual = True          # Lamp only reacts to remote control if True
lamp_override = False       # Remote control state
lamp_manual_flag = False    # 1 = New manual override to be processed
lamp_remote_trig = False    # Pending remote trigger request
mic = False
amb = False

def sync_states(full:bool):
    flags = [
        "mic_1" if mic else "mic_0",
        "amb_1" if amb else "amb_0"
    ]
    if(full):
        flags.append("on" if lamp_state else "off")
        flags.append("manual" if lamp_manual else "auto")
    print(f"Tx SYNC [{' '.join(flags)}]")
    client.send(ControlMessage(command="SYNC", data=','.join(flags)))    

def rxHandler(msg:ControlMessage):
    global lamp_manual, lamp_override, lamp_manual_flag, lamp_remote_trig, mic, amb, DUTY_CYCLE
    print(f"Rx cmd {msg.command} [{msg.data}]")
    if(msg.command == "CMD_MODE"):     lamp_manual = msg.data == "manual"
    elif(msg.command == "ID_REQ"):     client.send(ControlMessage(command="ID", data=DEVICE_ID))
    elif(msg.command == "CMD_TRIG"):   lamp_remote_trig = True
    elif(msg.command == "CMD_SWITCH"): 
        lamp_override = True if(msg.data == "on") else (False if(msg.data == "off") else lamp_override)
        lamp_manual_flag = True
    elif(msg.command == "SYNC_REQ"):   sync_states(full=("full" in msg.data))
    elif(msg.command == "PWM_DUTY"):   DUTY_CYCLE = float(str(msg.data).strip())
    elif(msg.command == "AMB_ADC_THR"): lampctl.AMB_ADC_THR = int(str(msg.data).strip())
    elif(msg.command == "MIC_ADC_THR"): lampctl.MIC_ADC_THR = int(str(msg.data).strip())

#* TCP Uplink connection
client = TCPClient("192.168.31.243", 9000, rxHandler)

def report_on(note:str|None = None):
    if(connected): client.send(ControlMessage("REP_ON", note))

def report_off(note:str|None = None):
    if(connected): client.send(ControlMessage("REP_OFF", note))

def report_adc(data_1:list[tuple[float, int]], data_2:list[tuple[float, int]]):
    if(connected): 
        client.send(ControlMessage("ADC_DATA_1", data_1))
        client.send(ControlMessage("ADC_DATA_2", data_2))

#* RPi client entry point
def main():
    global connected, lamp_cnt, lamp_manual_flag, lamp_manual, lamp_override, lamp_remote_trig, mic, amb, \
            ADC_PRESENT, AMB_USE_ADC, ADC_DATARATE, ADC_OVERSAMPLE, adc_records
    parser = argparse.ArgumentParser(description="RPi Lamp Client")
    parser.add_argument("-a", action="store_true", help="Enable ADC if possible")
    parser.add_argument("-u", action="store_true", help="Use ADC data for ambient light sensing")
    parser.add_argument("-r", type=int, default=None, help="ADC update data rate /Hz")
    parser.add_argument("-o", type=int, default=None, help="ADC oversampling ratio")
    args = parser.parse_args()

    # Update lampctl.py constants
    if args.a:
        ADC_PRESENT = True
    else:
        ADC_PRESENT = False
    AMB_USE_ADC = args.u
    if args.r is not None:
        ADC_DATARATE = args.r
    if args.o is not None:
        ADC_OVERSAMPLE = args.o

    print("Hardware init...")
    lampctl.lampctl_init()
    print("Connecting to server...", end="")
    if(client.connect() == False):
        print("CONNECTION FAILED")
        print("Lamp will now function without server.")
    else:
        print("SUCCESS")
        connected = True

    #* Main loop
    lamp_state = False
    mic = lampctl.lampctl_readMicAmp()
    amb = lampctl.lampctl_readAmbientLight()
    try:
        while(True):
            nmic = lampctl.lampctl_readMicAmp()
            namb = lampctl.lampctl_readAmbientLight()
            sync = (nmic != mic) or (namb != amb)
            # if(sync):   print(f"sync mic {mic}->{nmic} amb {amb}->{namb}") #? Debug
            mic = nmic
            amb = namb
            # print(f"mic {mic} amb {1 if amb else 0}") #? Debug
            if(sync):
                sync_states(full=False)

            if(ADC_PRESENT and len(lampctl.adc_records[0]) > 0):
                    report_adc(list(lampctl.adc_records[0]), list(lampctl.adc_records[1]))
                    # lampctl.adc_records[0].clear()
                    # lampctl.adc_records[1].clear()

            if(lamp_manual):
                # lamp is in manual mode
                if(lamp_manual_flag):
                    # lampctl.lampctl_setLamp(lamp_override)
                    lamp_state = lamp_override
                    if(lamp_override):  report_on("Manual override")
                    else:               report_off("Manual override")
                    lamp_manual_flag = False
            else:
                # auto mode
                # read sensor & turn on lamp
                if((mic and not amb) or (lamp_remote_trig)):
                    lamp_cnt = int(LAMP_DELAY / SENSOR_POLL_INTERVAL)
                    # lampctl.lampctl_setLamp(True)
                    report_on("Remote trigger" if lamp_remote_trig else "Sound captured")
                    lamp_state = True
                    lamp_remote_trig = False
                # lamp delay
                if(lamp_cnt > 0):
                    lamp_cnt -= 1
                    if(lamp_cnt == 0): # lamp off
                        # lampctl.lampctl_setLamp(False)
                        lamp_state = False
                        report_off("Timeout")

            # time.sleep(SENSOR_POLL_INTERVAL)
            if(lamp_state == True):
                for _ in range(int(SENSOR_POLL_INTERVAL / 0.01)):
                    lampctl.lampctl_setLamp(True)
                    time.sleep(0.01 * DUTY_CYCLE)
                    lampctl.lampctl_setLamp(False)
                    time.sleep(0.01 * (1 - DUTY_CYCLE))
            else:
                lampctl.lampctl_setLamp(False)
                time.sleep(SENSOR_POLL_INTERVAL)

    except KeyboardInterrupt:
        print("Exiting...")
        client.close()
        connected = False
        lampctl.lampctl_deinit()
        return

if(__name__ == "__main__"):
    """
    Accepted flags:
    -a          Enable ADC if possible
    -u          Use ADC data instead of digital input for ambient light sensing, if ADC available
    -r <rate>   ADC update data rate /Hz
    -o <ovsmpl> ADC oversampling ratio
    """
    main()


