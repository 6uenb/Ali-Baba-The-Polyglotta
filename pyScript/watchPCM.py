import serial
import numpy as np
import matplotlib.pyplot as plt

PORT = "/dev/ttyACM1"
SAMPLE_RATE = 16000
PCM_SAMPLES = 256  # mỗi chunk

ser = serial.Serial(PORT, 115200, timeout=2)

# Thu 3 giây
n_chunks = int(3 * SAMPLE_RATE / PCM_SAMPLES)
collected = []

print(f"Thu {n_chunks} chunks...")
for i in range(n_chunks):
    raw = ser.read(PCM_SAMPLES * 2)
    if len(raw) == PCM_SAMPLES * 2:
        collected.append(np.frombuffer(raw, dtype=np.int16))

ser.close()

audio = np.concatenate(collected)
t = np.arange(len(audio)) / SAMPLE_RATE

plt.figure(figsize=(12, 4))
plt.plot(t, audio)
plt.title("PCM 16kHz - 3 giây")
plt.xlabel("Thời gian (s)")
plt.ylabel("Amplitude")
plt.tight_layout()
plt.savefig("waveform.png")
plt.show()
print(f"Min: {audio.min()}, Max: {audio.max()}, Mean: {audio.mean():.1f}")