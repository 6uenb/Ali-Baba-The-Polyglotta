#!/usr/bin/env python3
"""
monitor_inference.py — Monitor Edge Impulse inference results from STM32F407.

Mode A (Debug): Board sends both raw audio (binary) AND JSON inference results
through USB CDC. This script filters out JSON lines and displays them.

Usage:
    python3 monitor_inference.py [port]
    
    port: Serial port (default: /dev/ttyACM0)

JSON output format from InferenceTask:
    {"event":"unlock","confidence":0.95,"dsp_ms":120,"nn_ms":15}
    {"event":"reject","label":"noise","confidence":0.85,"dsp_ms":118,"nn_ms":14}
"""

import serial
import sys
import json
import time
from datetime import datetime

def find_port():
    """Try common port names."""
    import glob
    ports = glob.glob('/dev/ttyACM*') + glob.glob('/dev/ttyUSB*')
    if ports:
        return sorted(ports)[0]
    return '/dev/ttyACM0'

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else find_port()
    baud = 115200  # CDC baud rate (ignored by USB CDC, but required by pyserial)

    print(f"=== Opensesame Inference Monitor ===")
    print(f"Port: {port}")
    print(f"Waiting for board output...")
    print(f"{'='*60}")
    print(f"{'Time':>10} | {'Event':>8} | {'Label':>12} | {'Conf':>6} | {'DSP':>5} | {'NN':>4}")
    print(f"{'-'*10}-+-{'-'*8}-+-{'-'*12}-+-{'-'*6}-+-{'-'*5}-+-{'-'*4}")

    try:
        ser = serial.Serial(port, baud, timeout=0.1)
    except serial.SerialException as e:
        print(f"\n❌ Cannot open {port}: {e}")
        print(f"   Try: sudo chmod 666 {port}")
        print(f"   Or run with correct port: python3 {sys.argv[0]} /dev/ttyACM1")
        sys.exit(1)

    buf = b""
    keyword_count = 0
    total_count = 0

    try:
        while True:
            data = ser.read(1024)
            if not data:
                continue
            
            buf += data
            
            # Look for complete JSON lines (terminated by \r\n)
            while b'\n' in buf:
                line, buf = buf.split(b'\n', 1)
                line = line.strip()
                
                # Skip empty lines
                if not line:
                    continue
                
                # The line might have binary data before the JSON string
                start = line.find(b'{')
                end = line.rfind(b'}')
                if start == -1 or end == -1 or start > end:
                    continue
                    
                json_candidate = line[start:end+1]
                
                try:
                    obj = json.loads(json_candidate.decode('utf-8', errors='ignore'))
                except (json.JSONDecodeError, UnicodeDecodeError):
                    continue
                
                total_count += 1
                now = datetime.now().strftime("%H:%M:%S")
                event = obj.get('event', '?')
                label = obj.get('label', 'vung_oi_mo_ra_vn' if event == 'unlock' else '?')
                conf = obj.get('confidence', 0)
                dsp_ms = obj.get('dsp_ms', 0)
                nn_ms = obj.get('nn_ms', 0)
                
                if event == 'unlock':
                    keyword_count += 1
                    icon = "🟢"
                else:
                    icon = "🔴"
                
                print(f"{now:>10} | {icon} {event:>5} | {label:>12} | {conf:>5.1%} | {dsp_ms:>4}ms | {nn_ms:>3}ms")
                
    except KeyboardInterrupt:
        print(f"\n{'='*60}")
        print(f"Summary: {keyword_count} keywords detected / {total_count} total inferences")
        ser.close()
        print("Bye!")

if __name__ == "__main__":
    main()
