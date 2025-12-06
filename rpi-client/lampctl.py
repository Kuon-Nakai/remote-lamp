# Lamp hardware controller

import RPi.GPIO as GPIO
from collections import deque
from adc122s051 import ADC122S051
from time import time
from threading import Thread

OUTPUT_PIN = 18
MIC_INPUT_PIN = 27
OPT_INPUT_PIN = 22 # todo

ADC_PRESENT = True
ADC_REC_LEN = 128
ADC_DATARATE = 100
ADC_OVERSAMPLE = 20
AMB_USE_ADC = True
MIC_USE_ADC = False
AMB_ADC_THR = 3474 # ~2.8V
MIC_ADC_THR = 300

adc_records:list[deque[tuple[float, int]]] # len = 2
hadc:ADC122S051
_amb_state:bool = False #! Do NOT directly read - use getAmbState() instead!
_mic_state:bool = False #! Do NOT directly read - use getMicState() instead!

_handler_run = True
def _adc_dataHandler():
    global _amb_state, _mic_state
    while(_handler_run):
        ch1, ch2 = hadc.qValues.get()
        timestamp = time()
        adc_records[0].append((timestamp, ch1))
        adc_records[1].append((timestamp, ch2))
        # if(USE_ADC_THR and hadc.alarm_ch2.is_set()):
        # print(ch1) #? Debug
        if(MIC_USE_ADC and ch1 > MIC_ADC_THR):  _mic_state = True
        if(AMB_USE_ADC and ch2 > AMB_ADC_THR):  
            # print(f"ch2 {ch2} > {AMB_ADC_THR}")
            _amb_state = True
        # else:
            # print(f"ch2 {ch2} < {AMB_ADC_THR}")

def lampctl_init():
    global adc_records, hadc, ADC_PRESENT, AMB_USE_ADC, MIC_USE_ADC
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(OUTPUT_PIN, GPIO.OUT, initial=0)
    GPIO.setup(MIC_INPUT_PIN, GPIO.IN, GPIO.PUD_DOWN)
    GPIO.setup(OPT_INPUT_PIN, GPIO.IN, GPIO.PUD_DOWN)
    if(ADC_PRESENT):
        hadc = ADC122S051(spiPort=0, spiDevice=0, watchdog_ch2=AMB_ADC_THR, avg_len=ADC_OVERSAMPLE, ch1_mode="vpp", ch2_mode="direct")
        if(not hadc.test_connection()):
            print("[lampctl] ADC connection test failed - ditching ADC")
            ADC_PRESENT = False
            AMB_USE_ADC = False
            MIC_USE_ADC = False
        else:
            adc_records = [deque(maxlen=ADC_REC_LEN), deque(maxlen=ADC_REC_LEN)]
            print("[lampctl] Starting ADC & data handler daemon...", end="")
            Thread(name="adc-data-handler", target=_adc_dataHandler, daemon=True).start()
            print("[1]", end="")
            hadc.startDaemon(sampleRate=ADC_DATARATE * ADC_OVERSAMPLE)
            print("[2] - done!")
            print(f"[lampctl] ADC data rate {ADC_DATARATE}, oversample {ADC_OVERSAMPLE}, sample rate {ADC_DATARATE * ADC_OVERSAMPLE}") #? Debug
    print("[lampctl] hardware support init complete!")

def getAmbState():
    global _amb_state
    state = _amb_state
    _amb_state = False
    # print(f"amb = {state}") #? Debug
    return state

def getMicState():
    global _mic_state
    state = _mic_state
    _mic_state = False
    # print(f"mic = {state}") #? Debug
    return state

def lampctl_deinit():
    global _handler_run
    if(ADC_PRESENT):
        hadc.deinit()
        _handler_run = False
    GPIO.cleanup()

def lampctl_setLamp(enable:bool=True):
    GPIO.output(OUTPUT_PIN, enable)

def lampctl_readMicAmp() -> bool:
    if(MIC_USE_ADC):
        return getMicState()
    return GPIO.input(MIC_INPUT_PIN)

def lampctl_readAmbientLight() -> bool:
    if(AMB_USE_ADC):
        return getAmbState()
    return GPIO.input(OPT_INPUT_PIN)

# if __name__ == "__main__":
#     lampctl_init()
