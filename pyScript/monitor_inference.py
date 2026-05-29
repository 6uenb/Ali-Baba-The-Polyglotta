#!/usr/bin/env python3
"""
monitor_inference.py — Monitor Edge Impulse inference results and capture WAV dumps.

This script monitors the USB CDC serial connection, prints ASCII logs, and automatically
captures and reconstructs raw PCM audio dumps into WAV files for further analysis on PC.

Usage:
    python3 pyScript/monitor_inference.py [port]
"""

import serial
import sys
import os
import wave
import time
from datetime import datetime

def find_port():
    """Try to find the correct STM32 Virtual ComPort using USB VID/PID or descriptions."""
    try:
        import serial.tools.list_ports
        ports = list(serial.tools.list_ports.comports())
        
        # 1. Prioritize STM32 Virtual ComPort (VID: 1155 / 0x0483, PID: 22336 / 0x5740)
        for p in ports:
            if p.vid == 1155 and p.pid == 22336:
                return p.device
                
        # 2. Fallback to any port with 'Virtual' or 'CDC' in description
        for p in ports:
            if p.description and ("Virtual" in p.description or "CDC" in p.description):
                return p.device
                
        # 3. Fallback to /dev/ttyACM1 (often the CDC ComPort when ST-Link is on ACM0)
        acm_devices = sorted([p.device for p in ports if 'ACM' in p.device or 'USB' in p.device])
        if len(acm_devices) > 1:
            # If ttyACM0 and ttyACM1 are present, pick ttyACM1 as VCP
            for dev in acm_devices:
                if '1' in dev:
                    return dev
            return acm_devices[-1]
        elif acm_devices:
            return acm_devices[0]
    except Exception:
        pass
    
    # Absolute default fallback
    import glob
    acm_ports = glob.glob('/dev/ttyACM*') + glob.glob('/dev/ttyUSB*')
    if len(acm_ports) > 1:
        for port in acm_ports:
            if '1' in port:
                return port
        return sorted(acm_ports)[-1]
    elif acm_ports:
        return sorted(acm_ports)[0]
    return '/dev/ttyACM0'

def save_wav_file(raw_pcm, score_vn, score_en, score_de, score_noise, score_unknown):
    """Saves the raw PCM bytes into a structured WAV file based on accuracy score."""
    scores = {
        'vung_oi_mo_ra_vn': score_vn,
        'open_sesame_en': score_en,
        'sesam_oeffne_dich_de': score_de,
        'noise': score_noise,
        'unknown': score_unknown
    }
    
    # Determine best keyword among targets
    best_keyword = 'vung_oi_mo_ra_vn'
    best_score = score_vn
    for kw in ['open_sesame_en', 'sesam_oeffne_dich_de']:
        if scores[kw] > best_score:
            best_score = scores[kw]
            best_keyword = kw
            
    # Classify directory based on high accuracy (85%) threshold
    if best_score >= 0.85:
        folder = os.path.join("inferences", "confident", best_keyword)
    else:
        folder = os.path.join("inferences", "uncertain", best_keyword)
        
    os.makedirs(folder, exist_ok=True)
    
    # Create filename: YYYYMMDD_HHMMSS_<best_keyword>_score<XX>.wav
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{timestamp}_{best_keyword}_score{int(best_score*100)}.wav"
    filepath = os.path.join(folder, filename)
    
    try:
        with wave.open(filepath, 'wb') as wav_file:
            wav_file.setnchannels(1)             # Mono
            wav_file.setsampwidth(2)            # 16-bit PCM (2 bytes per sample)
            wav_file.setframerate(16000)        # 16 kHz
            wav_file.writeframes(raw_pcm)
        print(f"💾 [Saved WAV] -> {filepath} (Scores: VN:{score_vn:.2f} EN:{score_en:.2f} DE:{score_de:.2f})")
    except Exception as e:
        print(f"❌ Failed to save WAV file: {e}")

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else find_port()
    baud = 115200

    print(f"=== Opensesame Keyword Spotter Monitor ===")
    print(f"Port: {port} | Baud: {baud}")
    print(f"Saving dumps to: inferences/confident/ and inferences/uncertain/")
    print(f"Waiting for board output...")
    print(f"{'='*60}")

    try:
        ser = serial.Serial(port, baud, timeout=1.0)
    except serial.SerialException as e:
        print(f"\n❌ Cannot open {port}: {e}")
        print(f"   Try: sudo chmod 666 {port}")
        print(f"   Or run with correct port: python3 {sys.argv[0]} /dev/ttyACM1")
        sys.exit(1)

    try:
        while True:
            line = ser.readline()
            if not line:
                continue
            
            # Check for WAV dump start trigger (using 'in' is robust against leading carriage returns/garbage bytes)
            if b"START_AUDIO_DUMP:" in line:
                try:
                    # Find start of the header to ignore any leading carriage returns/junk
                    idx = line.find(b"START_AUDIO_DUMP:")
                    header_line = line[idx:]
                    parts = header_line.decode('utf-8', errors='ignore').strip().split(':')
                    
                    # format: START_AUDIO_DUMP:score_vn:score_en:score_de:score_noise:score_unknown:samples_count
                    score_vn = float(parts[1])
                    score_en = float(parts[2])
                    score_de = float(parts[3])
                    score_noise = float(parts[4])
                    score_unknown = float(parts[5])
                    samples_count = int(parts[6])
                    
                    print(f"📥 [Receiving Audio Dump] {samples_count} samples...")
                    
                    # Read binary raw PCM (2 bytes per sample)
                    bytes_to_read = samples_count * 2
                    raw_pcm = b""
                    
                    ser.timeout = 0.1
                    last_receive_time = time.time()
                    while len(raw_pcm) < bytes_to_read:
                        chunk = ser.read(bytes_to_read - len(raw_pcm))
                        if not chunk:
                            if time.time() - last_receive_time > 5.0: 
                                print("❌ Dump Timeout: Connection lost during dump (no bytes received for 5 seconds).")
                                break
                            continue
                        raw_pcm += chunk
                        last_receive_time = time.time() # Reset inactivity timer
                    
                    ser.timeout = 1.0 # Restore default timeout
                    
                    # Read lines to find END_AUDIO_DUMP footer (robust against extra newlines)
                    footer_found = False
                    for _ in range(5):
                        footer = ser.readline()
                        if b"END_AUDIO_DUMP" in footer:
                            footer_found = True
                            break
                            
                    if footer_found:
                        save_wav_file(raw_pcm, score_vn, score_en, score_de, score_noise, score_unknown)
                    else:
                        print("⚠️ Warning: END_AUDIO_DUMP footer not found in serial stream.")
                except Exception as ex:
                    print(f"❌ Error processing audio dump: {ex}")
            else:
                # Normal ASCII log print
                try:
                    decoded = line.decode('utf-8', errors='ignore').strip()
                    if decoded:
                        if decoded.startswith("INF:") or decoded.startswith("DOOR_") or decoded.startswith("SYSTEM_") or decoded.startswith("PENALTY_"):
                            print(f"📣 {decoded}")
                        else:
                            print(decoded)
                except Exception:
                    pass
                
    except KeyboardInterrupt:
        print(f"\n{'='*60}")
        ser.close()
        print("Exit Monitor.")

if __name__ == "__main__":
    main()
