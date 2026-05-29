import serial
import numpy as np
import scipy.io.wavfile as wavfile
import sys
import subprocess

PORT = "/dev/ttyACM1"
BAUD = 115200
SAMPLE_RATE = 16000
EXPECTED_SAMPLES = 40000
EXPECTED_BYTES = EXPECTED_SAMPLES * 2  # 80,000 bytes (16-bit PCM)

print("Connecting to STM32 board on port:", PORT)
try:
    ser = serial.Serial(PORT, BAUD, timeout=1)
    ser.reset_input_buffer()
    print("✓ Connected successfully!")
except Exception as e:
    print(f"❌ Error: Cannot connect to {PORT}. ({e})")
    sys.exit(1)

print("\n" + "="*60)
print("         SLIDING WINDOW DUMP RECORDER")
print(" 1. Speak into the mic (e.g. say 'Open Sesame').")
print(" 2. Press the blue button (PA0) on the STM32 board.")
print(" 3. This script will detect the dump and save it to 'dump.wav'.")
print("="*60 + "\n")

print("Waiting for DUMP_START signal from board...")

try:
    while True:
        # Read line to look for DUMP_START
        line = ser.readline()
        if b"DUMP_START" in line:
            print("▶ DUMP_START detected! Receiving 40,000 samples (2.5s)...")
            
            # Read exactly 80,000 bytes
            raw_audio = bytearray()
            while len(raw_audio) < EXPECTED_BYTES:
                chunk = ser.read(min(EXPECTED_BYTES - len(raw_audio), 1024))
                if not chunk:
                    print("⚠️ Timeout or connection lost during dump.")
                    break
                raw_audio.extend(chunk)
                
            if len(raw_audio) == EXPECTED_BYTES:
                print("✓ Received all 40,000 samples successfully.")
                # Convert to numpy array
                audio_data = np.frombuffer(raw_audio, dtype=np.int16)
                
                # Save as WAV file
                wav_path = "dump.wav"
                wavfile.write(wav_path, SAMPLE_RATE, audio_data)
                print(f"💾 Saved to '{wav_path}'")
                
                # Playback using aplay
                print("🔊 Playing back recorded audio...")
                try:
                    subprocess.run(["aplay", "-r", str(SAMPLE_RATE), "-f", "S16_LE", "-c", "1", wav_path])
                except Exception as e:
                    print(f"⚠️ Playback failed: {e}")
            else:
                print(f"❌ Failed: Received only {len(raw_audio)} bytes.")
                
            print("\nWaiting for next dump (Speak and press PA0 again)...")
            ser.reset_input_buffer()

except KeyboardInterrupt:
    print("\nExiting dump recorder. Done.")
finally:
    try:
        ser.close()
    except Exception:
        pass
