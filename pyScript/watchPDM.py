import serial
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation

PORT = "/dev/ttyACM1"        # Windows: COMx | Linux/Mac: /dev/ttyACM0
BAUD = 115200        # USB CDC — baud thực ra ignored, nhưng cần set
CHUNK_SAMPLES = 256  # 256 uint16 mỗi lần nhận

ser = serial.Serial(PORT, BAUD, timeout=1)

fig, ax = plt.subplots()
x = np.arange(CHUNK_SAMPLES)
line, = ax.plot(x, np.zeros(CHUNK_SAMPLES))
ax.set_ylim(0, 65535)
ax.set_title("PDM Raw Data (uint16)")
ax.set_xlabel("Sample index")
ax.set_ylabel("Value (raw PDM word)")

def update(frame):
    raw = ser.read(CHUNK_SAMPLES * 2)  # 2 bytes per uint16
    if len(raw) == CHUNK_SAMPLES * 2:
        data = np.frombuffer(raw, dtype=np.uint16)
        line.set_ydata(data)
    return line,

ani = animation.FuncAnimation(fig, update, interval=50, blit=True)
plt.tight_layout()
plt.show()