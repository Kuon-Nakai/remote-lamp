# Lamp hardware controller

import RPi.GPIO as GPIO

OUTPUT_PIN = 18
MIC_INPUT_PIN = 4
OPT_INPUT_PIN = 5 # todo

def lampctl_init():
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(OUTPUT_PIN, GPIO.OUT, initial=0)
    GPIO.setup(MIC_INPUT_PIN, GPIO.IN, GPIO.PUD_DOWN)
    GPIO.setup(OPT_INPUT_PIN, GPIO.IN, GPIO.PUD_DOWN)

def lampctl_deinit():
    GPIO.cleanup()

def lampctl_setLamp(enable:bool=True):
    GPIO.output(OUTPUT_PIN, enable)

def lampctl_readMicAmp() -> bool:
    return GPIO.input(MIC_INPUT_PIN)

def lampctl_readAmbientLight() -> bool:
    return GPIO.input(OPT_INPUT_PIN)

if __name__ == "__main__":
    lampctl_init()
