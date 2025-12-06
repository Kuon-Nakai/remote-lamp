import spidev as spi
import threading
from queue import Queue
from time import sleep
from typing import Literal

class ADC122S051:
    ch1:int
    ch2:int
    awd_ch1:int = 0xFFFF # Analog watchdog
    awd_ch2:int = 0xFFFF
    alarm_ch1:threading.Event
    alarm_ch2:threading.Event
    qValues:Queue[tuple[int, int]]

    def __init__(self, spiPort:int, spiDevice:int, watchdog_ch1:int = 0xFFFF, watchdog_ch2:int = 0xFFFF,
                 avg_len:int = 1, qlen:int = 64, ch1_mode:Literal['direct', 'vpp'] = 'direct', ch2_mode:Literal['direct', 'vpp'] = 'direct'):
        self._hspi = spi.SpiDev()
        self._hspi.open(spiPort, spiDevice)
        # self._hspi.bits_per_word = 16 #* Not supported
        self._hspi.max_speed_hz = 8_000_000 # Fsck = 8 MHz
        self._hspi.mode = 3 # CPOL = 1, CPHA = 1
        self.awd_ch1 = watchdog_ch1
        self.awd_ch2 = watchdog_ch2
        self.alarm_ch1 = threading.Event()
        self.alarm_ch2 = threading.Event()
        self.avg_len = avg_len
        self.qValues = Queue(maxsize=qlen)
        self._avgBuf1 = [0] * avg_len
        self._avgBuf2 = [0] * avg_len
        self._modes = (ch1_mode, ch2_mode)
    
    def deinit(self):
        if(self._running):
            self._running = False
        if(self._hspi is not None):
            self._hspi.close()
            self._hspi = None

    def test_connection(self) -> bool:
        try:
            resp:list[int] = self._hspi.xfer2([0x00, 0x00]) # type: ignore
            # if((resp[0] == 0x00 and resp[1] == 0x00) or ((resp[0] & 0xF0) != 0x00)):
            if((resp[0] & 0xF0) != 0x00):
                raise ValueError(f"Response invalid ({resp})")
        except (IOError, OSError, ValueError) as e:
            print("ADC122S051 SPI connection test FAILED:", e)
            return False
        return True

    def once_2ch(self) -> tuple[int, int]:
        resp:list[int] = self._hspi.xfer2([0x08, 0x00, 0x00, 0x00]) # type: ignore
        self.ch1 = (resp[0] << 8) | resp[1]
        self.ch2 = (resp[2] << 8) | resp[3]
        if(self.ch1 > 0x0FFF):  print(f"[ADC] CH1 value overflow: {self.ch1}")
        if(self.ch2 > 0x0FFF):  print(f"[ADC] CH2 value overflow: {self.ch2}")
        return (self.ch1, self.ch2)
    
    def startDaemon(self, sampleRate:int):
        self._delay = 1 / sampleRate
        self._running = True
        threading.Thread(name="ADC122S051-spi-daemon", target=self._run, daemon=True).start()

    def _run(self):
        cnt = self.avg_len
        while(self._running):
            self.once_2ch()
            if(self.ch1 > self.awd_ch1):    self.alarm_ch1.set()
            else:                           self.alarm_ch1.clear()
            if(self.ch2 > self.awd_ch2):    self.alarm_ch2.set()
            else:                           self.alarm_ch2.clear()
            cnt -= 1
            self._avgBuf1[cnt] = self.ch1
            self._avgBuf2[cnt] = self.ch2
            if(cnt == 0):
                vch1:int
                vch2:int
                if(self._modes[0] == "direct"):
                    vch1 = int(sum(self._avgBuf1) / self.avg_len)
                elif(self._modes[0] == "vpp"):
                    vch1 = int(max(self._avgBuf1) - min(self._avgBuf1))

                if(self._modes[1] == "direct"):
                    vch2 = int(sum(self._avgBuf2) / self.avg_len)
                elif(self._modes[1] == "vpp"):
                    vch2 = int(max(self._avgBuf2) - min(self._avgBuf2))

                # ! Warning - raises error if q full
                self.qValues.put_nowait((vch1, vch2))
                cnt = self.avg_len
            sleep(self._delay)

if __name__ == "__main__":
    dev = ADC122S051(0, 0)
    if(not dev.test_connection()):
        print("Please check hardware connection")
        exit()
    print("Connection to ADC122S051 good")
    print("Read both channels:", dev.once_2ch(), "/4095")

