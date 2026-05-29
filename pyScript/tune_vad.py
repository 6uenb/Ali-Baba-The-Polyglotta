import serial
import numpy as np
import sys

PORT = "/dev/ttyACM1"
BAUD = 115200
CHUNK_SIZE = 256  # 256 samples per chunk sent by the board (512 bytes)

print("Connecting to STM32 board on port:", PORT)
try:
    ser = serial.Serial(PORT, BAUD, timeout=1)
    # Flush input buffer to clear stale data
    ser.reset_input_buffer()
    print("✓ Connected successfully!")
except Exception as e:
    print(f"❌ Error: Cannot connect to {PORT}. ({e})")
    print("Please check if the USB CDC cable is plugged in and if you are using the correct port.")
    sys.exit(1)

print("\n" + "="*50)
print("          VAD ENERGY TUNING TOOL")
print(" Speak into the mic to observe energy level.")
print(" Press Ctrl+C to exit.")
print("="*50 + "\n")

max_energy = 0

try:
    while True:
        # Read one block of 256 samples (512 bytes)
        raw_data = ser.read(CHUNK_SIZE * 2)
        if len(raw_data) < CHUNK_SIZE * 2:
            continue
        
        # Convert bytes to 16-bit signed integers
        samples = np.frombuffer(raw_data, dtype=np.int16)
        
        # Calculate average absolute energy (matches STM32: sum(abs(x)) / len)
        energy = int(np.mean(np.abs(samples)))
        
        if energy > max_energy:
            max_energy = energy
            
        # Draw ASCII bar graph (scale: 1 character per 15 energy units, max 50 chars)
        bar_len = min(50, energy // 15)
        bar = "█" * bar_len + "░" * (50 - bar_len)
        
        # Color code: Blue (Silence), Green (Soft noise), Yellow (Speech), Red (Loud/Close Speech)
        if energy < 50:
            color = "\033[94m"    # Blue
        elif energy < 150:
            color = "\033[92m"    # Green
        elif energy < 500:
            color = "\033[93m"    # Yellow
        else:
            color = "\033[91m"    # Red
            
        reset_color = "\033[0m"
        
        sys.stdout.write(f"\r{color}[{bar}] Current Energy: {energy:<5} | Max: {max_energy:<5}{reset_color}")
        sys.stdout.flush()

except KeyboardInterrupt:
    print("\n\nExiting tuning tool. Done.")
finally:
    try:
        ser.close()
    except Exception:
        pass
