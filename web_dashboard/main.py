#!/usr/bin/env python3
import os
import sys
import time
import json
import wave
import glob
import threading
import asyncio
import numpy as np
from datetime import datetime
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from analyzer import analyze_spectral_rejection

app = FastAPI(title="Opensesame Smart Lock Dashboard")

# Global list of connected websockets
connected_clients = set()
connection_status = {"status": "disconnected", "detail": "Not connected"}
last_mcu_state = {"state": "LOCKED", "counter": 0}
main_loop = None

# Lock for serial sending or status updates
status_lock = threading.Lock()

class SerialReader(threading.Thread):
    def __init__(self, port_callback, event_callback):
        super().__init__()
        self.port_callback = port_callback
        self.event_callback = event_callback
        self.running = True
        self.ser = None
        self.last_counter = -1
        self.SHARED_KEY = 0x51554E47  # "QUNG" pre-shared key
        self.daemon = True

    def find_port(self):
        try:
            import serial.tools.list_ports
            ports = list(serial.tools.list_ports.comports())
            
            # 1. Prioritize STM32 Virtual ComPort (VID: 1155, PID: 22336)
            for p in ports:
                if p.vid == 1155 and p.pid == 22336:
                    return p.device
                    
            # 2. Fallback to description check
            for p in ports:
                if p.description and ("Virtual" in p.description or "CDC" in p.description):
                    return p.device
                    
            # 3. Fallback to /dev/ttyACM1 or ACM devices
            acm_devices = sorted([p.device for p in ports if 'ACM' in p.device or 'USB' in p.device])
            if len(acm_devices) > 1:
                for dev in acm_devices:
                    if '1' in dev:
                        return dev
                return acm_devices[-1]
            elif acm_devices:
                return acm_devices[0]
        except Exception:
            pass
            
        import glob
        acm_ports = glob.glob('/dev/ttyACM*') + glob.glob('/dev/ttyUSB*')
        if len(acm_ports) > 1:
            for port in acm_ports:
                if '1' in port:
                    return port
            return sorted(acm_ports)[-1]
        elif acm_ports:
            return sorted(acm_ports)[0]
        return None

    def stm32_crc32(self, data_words):
        """Emulates STM32 Hardware CRC32 (polynomial: 0x04C11DB7, initial: 0xFFFFFFFF, no reflection)."""
        crc = 0xFFFFFFFF
        for word in data_words:
            crc ^= word
            for _ in range(32):
                if crc & 0x80000000:
                    crc = ((crc << 1) ^ 0x04C11DB7) & 0xFFFFFFFF
                else:
                    crc = (crc << 1) & 0xFFFFFFFF
        return crc

    def verify_signature(self, cmd_id, counter, sig_str):
        try:
            received_sig = int(sig_str, 16)
            expected_sig = self.stm32_crc32([cmd_id, counter, self.SHARED_KEY])
            return received_sig == expected_sig
        except Exception:
            return False

    def run(self):
        while self.running:
            port = self.find_port()
            if not port:
                self.port_callback("disconnected", "No STM32 port detected. Scanning...")
                time.sleep(2)
                continue
                
            try:
                self.port_callback("connecting", f"Connecting to {port}...")
                import serial
                self.ser = serial.Serial(port, 115200, timeout=1.0)
                self.port_callback("connected", f"Connected to {port}")
            except Exception as e:
                self.port_callback("disconnected", f"Failed to open {port}: {e}")
                time.sleep(2)
                continue

            try:
                while self.running and self.ser and self.ser.is_open:
                    line = self.ser.readline()
                    if not line:
                        continue
                    
                    if b"START_AUDIO_DUMP:" in line:
                        self.handle_audio_dump(line)
                    else:
                        self.handle_ascii_line(line)
            except Exception as e:
                self.port_callback("disconnected", f"Serial connection lost: {e}")
            finally:
                if self.ser and self.ser.is_open:
                    self.ser.close()
                self.ser = None
                time.sleep(1)

    def handle_audio_dump(self, first_line):
        try:
            idx = first_line.find(b"START_AUDIO_DUMP:")
            header_line = first_line[idx:]
            parts = header_line.decode('utf-8', errors='ignore').strip().split(':')
            
            score_vn = float(parts[1])
            score_en = float(parts[2])
            score_de = float(parts[3])
            score_noise = float(parts[4])
            score_unknown = float(parts[5])
            samples_count = int(parts[6])
            
            self.event_callback({
                "type": "status_msg",
                "message": f"📥 Receiving audio dump ({samples_count} samples)..."
            })
            
            bytes_to_read = samples_count * 2
            raw_pcm = b""
            self.ser.timeout = 0.1
            last_receive_time = time.time()
            
            while len(raw_pcm) < bytes_to_read and self.running:
                chunk = self.ser.read(bytes_to_read - len(raw_pcm))
                if not chunk:
                    if time.time() - last_receive_time > 5.0:
                        self.event_callback({
                            "type": "status_msg",
                            "message": "❌ Dump Timeout: Connection lost during dump"
                        })
                        break
                    continue
                raw_pcm += chunk
                last_receive_time = time.time()
                
            self.ser.timeout = 1.0  # restore timeout
            
            footer_found = False
            for _ in range(5):
                footer = self.ser.readline()
                if b"END_AUDIO_DUMP" in footer:
                    footer_found = True
                    break
                    
            if footer_found and len(raw_pcm) == bytes_to_read:
                self.save_and_process_audio(raw_pcm, score_vn, score_en, score_de, score_noise, score_unknown)
            else:
                self.event_callback({
                    "type": "status_msg",
                    "message": "⚠️ Warning: Audio dump incomplete or missing footer"
                })
        except Exception as e:
            self.event_callback({
                "type": "status_msg",
                "message": f"❌ Error processing audio dump: {e}"
            })

    def save_and_process_audio(self, raw_pcm, score_vn, score_en, score_de, score_noise, score_unknown):
        scores = {
            'vung_oi_mo_ra_vn': score_vn,
            'open_sesame_en': score_en,
            'sesam_oeffne_dich_de': score_de,
            'noise': score_noise,
            'unknown': score_unknown
        }
        
        # Find best keyword among targets
        best_keyword = 'vung_oi_mo_ra_vn'
        best_score = score_vn
        for kw in ['open_sesame_en', 'sesam_oeffne_dich_de']:
            if scores[kw] > best_score:
                best_score = scores[kw]
                best_keyword = kw
                
        is_confident = best_score >= 0.85
        folder_type = "confident" if is_confident else "uncertain"
        
        # Paths relative to the project root
        current_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(current_dir)
        inferences_dir = os.path.join(project_root, "inferences", folder_type, best_keyword)
        os.makedirs(inferences_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{best_keyword}_score{int(best_score*100)}.wav"
        filepath = os.path.join(inferences_dir, filename)
        
        # Web access URL
        web_url = f"/inferences/{folder_type}/{best_keyword}/{filename}"
        
        try:
            with wave.open(filepath, 'wb') as wav_file:
                wav_file.setnchannels(1)             # Mono
                wav_file.setsampwidth(2)            # 16-bit PCM (2 bytes)
                wav_file.setframerate(16000)        # 16 kHz
                wav_file.writeframes(raw_pcm)
                
            # Convert PCM to numpy array for signal processing
            audio_data = np.frombuffer(raw_pcm, dtype=np.int16)
            
            # Compute ZCR and STE values
            zcr_val = int(np.sum(np.abs(np.diff(np.sign(audio_data))) > 1))
            ste_val = int(np.mean(np.abs(audio_data)))
            
            # Perform local spectral analysis
            if is_confident:
                spectral_class = "Access Granted"
                feedback = "Xác thực thành công. Khóa đã mở!"
                metrics_res = analyze_spectral_rejection(audio_data, 'mispronunciation', best_score, zcr_val, ste_val, best_keyword)
                spectral_metrics = metrics_res.get("metrics")
                spectrogram = metrics_res.get("spectrogram")
                pitch_contour = metrics_res.get("pitch_contour")
                energy_envelope = metrics_res.get("energy_envelope")
            else:
                reason_param = 'mispronunciation' if best_score >= 0.50 else 'incorrect_passphrase'
                analysis_res = analyze_spectral_rejection(audio_data, reason_param, best_score, zcr_val, ste_val, best_keyword)
                spectral_class = analysis_res["spectral_class"]
                feedback = analysis_res["feedback"]
                spectral_metrics = analysis_res.get("metrics")
                spectrogram = analysis_res.get("spectrogram")
                pitch_contour = analysis_res.get("pitch_contour")
                energy_envelope = analysis_res.get("energy_envelope")
            
            # Save metadata JSON next to the WAV file
            json_filepath = os.path.splitext(filepath)[0] + ".json"
            metadata = {
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "best_keyword": best_keyword,
                "best_score": float(best_score),
                "scores": scores,
                "zcr": zcr_val,
                "ste": ste_val,
                "is_confident": is_confident,
                "spectral_class": spectral_class,
                "feedback": feedback,
                "spectral_metrics": spectral_metrics,
                "spectrogram": spectrogram,
                "pitch_contour": pitch_contour,
                "energy_envelope": energy_envelope
            }
            with open(json_filepath, "w", encoding="utf-8") as f:
                json.dump(metadata, f, indent=4)
                
            # Compute log-scale FFT (0-5000Hz) with dynamic scaling and amplitude normalization
            fft_vals = np.abs(np.fft.rfft(audio_data.astype(np.float32) / 32768.0))
            crop_idx = int(len(fft_vals) * 5000 / 8000)
            fft_cropped = fft_vals[:crop_idx]
            fft_db = 20 * np.log10(fft_cropped + 1e-6)
            
            # Dynamic range scaling based on peak value of the sample
            max_db = np.max(fft_db)
            min_db = max_db - 50.0  # 50 dB dynamic range
            fft_norm = np.clip((fft_db - min_db) / (max_db - min_db + 1e-6), 0.0, 1.0)
            
            step_fft = max(1, len(fft_norm) // 100)
            reduced_fft = fft_norm[::step_fft][:100].tolist()
                
            # Downsample waveform to 500 points for visualization
            step_wave = max(1, len(audio_data) // 500)
            reduced_wave = audio_data[::step_wave][:500].tolist()
            reduced_wave = [float(x / 32768.0) for x in reduced_wave]
            
            # Send dump event
            self.event_callback({
                "type": "audio_dump",
                "filename": filename,
                "url": web_url,
                "scores": scores,
                "best_keyword": best_keyword,
                "best_score": best_score,
                "is_confident": is_confident,
                "waveform": reduced_wave,
                "fft": reduced_fft,
                "zcr": zcr_val,
                "ste": ste_val,
                "spectral_class": spectral_class,
                "feedback": feedback,
                "spectral_metrics": spectral_metrics,
                "spectrogram": spectrogram,
                "pitch_contour": pitch_contour,
                "energy_envelope": energy_envelope
            })
            
        except Exception as e:
            self.event_callback({
                "type": "status_msg",
                "message": f"❌ Failed to save/process WAV: {e}"
            })

    def handle_ascii_line(self, line):
        try:
            decoded = line.decode('utf-8', errors='ignore').strip()
            if not decoded:
                return
                
            self.event_callback({
                "type": "raw_log",
                "message": decoded
            })
            
            parts = decoded.split(":")
            cmd = parts[0]
            
            if cmd == "SYSTEM_BOOT":
                counter = int(parts[1])
                sig_str = parts[2]
                is_valid = self.verify_signature(0, counter, sig_str)
                if is_valid:
                    self.last_counter = 0
                self.event_callback({
                    "type": "mcu_event",
                    "event": "boot",
                    "counter": counter,
                    "signature": sig_str,
                    "is_valid": is_valid
                })
                
            elif cmd == "DOOR_UNLOCKED":
                counter = int(parts[1])
                sig_str = parts[2]
                confidence = float(parts[3])
                
                is_replay = counter <= self.last_counter
                is_valid = self.verify_signature(1, counter, sig_str)
                if is_valid and not is_replay:
                    self.last_counter = counter
                    
                self.event_callback({
                    "type": "mcu_event",
                    "event": "unlock",
                    "counter": counter,
                    "signature": sig_str,
                    "confidence": confidence,
                    "is_valid": is_valid,
                    "is_replay": is_replay
                })
                
            elif cmd == "DOOR_LOCKED":
                counter = int(parts[1])
                sig_str = parts[2]
                
                is_replay = counter <= self.last_counter
                is_valid = self.verify_signature(2, counter, sig_str)
                if is_valid and not is_replay:
                    self.last_counter = counter
                    
                self.event_callback({
                    "type": "mcu_event",
                    "event": "lock",
                    "counter": counter,
                    "signature": sig_str,
                    "is_valid": is_valid,
                    "is_replay": is_replay
                })
                
            elif cmd == "DOOR_REJECTED":
                counter = int(parts[1])
                sig_str = parts[2]
                reason = parts[3]
                confidence = float(parts[4])
                zcr = int(parts[5])
                ste = int(parts[6])
                
                is_replay = counter <= self.last_counter
                is_valid = self.verify_signature(3, counter, sig_str)
                if is_valid and not is_replay:
                    self.last_counter = counter
                
                # If confidence < 0.50, MCU will NOT dump audio, so we run the spectral fallback now
                spectral_analysis = None
                if confidence < 0.50:
                    spectral_analysis = analyze_spectral_rejection(b"", reason, confidence, zcr, ste)
                    
                event_data = {
                    "type": "mcu_event",
                    "event": "reject",
                    "counter": counter,
                    "signature": sig_str,
                    "reason": reason,
                    "confidence": confidence,
                    "zcr": zcr,
                    "ste": ste,
                    "is_valid": is_valid,
                    "is_replay": is_replay
                }
                if spectral_analysis:
                    event_data["spectral_class"] = spectral_analysis["spectral_class"]
                    event_data["feedback"] = spectral_analysis["feedback"]
                    
                self.event_callback(event_data)
        except Exception:
            pass

# Callback implementations
def on_port_status(status, detail):
    global connection_status
    with status_lock:
        connection_status = {"status": status, "detail": detail}
    broadcast_message({
        "type": "connection",
        "status": status,
        "detail": detail
    })

def on_serial_event(event):
    global last_mcu_state
    if event["type"] == "mcu_event":
        evt_type = event["event"]
        with status_lock:
            if evt_type == "unlock":
                last_mcu_state = {"state": "UNLOCKED", "counter": event["counter"]}
            elif evt_type == "lock":
                last_mcu_state = {"state": "LOCKED", "counter": event["counter"]}
            elif evt_type == "reject":
                # Check if this rejection triggers system lockout (rejections don't change state directly unless penalty)
                pass
    broadcast_message(event)

# Websocket sender utility
def broadcast_message(message):
    global main_loop
    if not connected_clients or not main_loop:
        return
    payload = json.dumps(message)
    
    async def send_to_all():
        for client in list(connected_clients):
            try:
                await client.send_text(payload)
            except Exception:
                pass
                
    asyncio.run_coroutine_threadsafe(send_to_all(), main_loop)

# Initialize and start Serial Reader Thread
serial_thread = SerialReader(on_port_status, on_serial_event)

@app.on_event("startup")
async def startup_event():
    global main_loop
    main_loop = asyncio.get_running_loop()
    serial_thread.start()

@app.on_event("shutdown")
def shutdown_event():
    serial_thread.running = False
    if serial_thread.is_alive():
        serial_thread.join(timeout=1.0)

# Websocket endpoint
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.add(websocket)
    
    # Send initial states
    await websocket.send_json({
        "type": "connection",
        "status": connection_status["status"],
        "detail": connection_status["detail"]
    })
    await websocket.send_json({
        "type": "initial_state",
        "state": last_mcu_state["state"],
        "counter": last_mcu_state["counter"]
    })
    
    try:
        while True:
            # We can receive commands from UI here (though manual locking is omitted per user request)
            data = await websocket.receive_text()
            pass
    except WebSocketDisconnect:
        connected_clients.remove(websocket)
    except Exception:
        if websocket in connected_clients:
            connected_clients.remove(websocket)

# API to list saved inferences
@app.get("/api/inferences")
def list_inferences():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(current_dir)
    inferences_dir = os.path.join(project_root, "inferences")
    
    files_list = []
    if not os.path.exists(inferences_dir):
        return files_list
        
    for cat in ["confident", "uncertain"]:
        cat_path = os.path.join(inferences_dir, cat)
        if not os.path.exists(cat_path):
            continue
        for kw in os.listdir(cat_path):
            kw_path = os.path.join(cat_path, kw)
            if not os.path.isdir(kw_path):
                continue
            for f in os.listdir(kw_path):
                if f.endswith(".wav"):
                    name_without_ext = os.path.splitext(f)[0]
                    parts = name_without_ext.split("_")
                    
                    timestamp = "Unknown"
                    if len(parts) >= 2:
                        date_str = parts[0]
                        time_str = parts[1]
                        if len(date_str) == 8 and len(time_str) == 6:
                            timestamp = f"{date_str[0:4]}-{date_str[4:6]}-{date_str[6:8]} {time_str[0:2]}:{time_str[2:4]}:{time_str[4:6]}"
                    
                    score = 0.0
                    for p in parts:
                        if p.startswith("score"):
                            try:
                                score = int(p.replace("score", "")) / 100.0
                            except:
                                pass
                                
                    rel_path = f"{cat}/{kw}/{f}"
                    files_list.append({
                        "filename": f,
                        "path": rel_path,
                        "url": f"/inferences/{rel_path}",
                        "keyword": kw,
                        "score": score,
                        "timestamp": timestamp,
                        "category": cat
                    })
                    
    files_list.sort(key=lambda x: x["filename"], reverse=True)
    return files_list

# API to get details of a specific WAV file
@app.get("/api/inferences/details")
def get_inference_details(path: str):
    current_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(current_dir)
    filepath = os.path.join(project_root, "inferences", path)
    
    resolved_path = os.path.abspath(filepath)
    inferences_dir = os.path.abspath(os.path.join(project_root, "inferences"))
    if not resolved_path.startswith(inferences_dir) or not os.path.exists(resolved_path):
        return {"error": "Invalid file path"}
        
    try:
        with wave.open(resolved_path, 'rb') as w:
            params = w.getparams()
            frames = w.readframes(params.nframes)
            audio_data = np.frombuffer(frames, dtype=np.int16)
            
        # Compute log-scale FFT (0-5000Hz) with dynamic scaling and amplitude normalization
        fft_vals = np.abs(np.fft.rfft(audio_data.astype(np.float32) / 32768.0))
        crop_idx = int(len(fft_vals) * 5000 / 8000)
        fft_cropped = fft_vals[:crop_idx]
        fft_db = 20 * np.log10(fft_cropped + 1e-6)
        
        # Dynamic range scaling
        max_db = np.max(fft_db)
        min_db = max_db - 50.0  # 50 dB dynamic range
        fft_norm = np.clip((fft_db - min_db) / (max_db - min_db + 1e-6), 0.0, 1.0)
        
        step_fft = max(1, len(fft_norm) // 100)
        reduced_fft = fft_norm[::step_fft][:100].tolist()
        
        step_wave = max(1, len(audio_data) // 500)
        reduced_wave = audio_data[::step_wave][:500].tolist()
        reduced_wave = [float(x / 32768.0) for x in reduced_wave]
        
        json_path = os.path.splitext(resolved_path)[0] + ".json"
        
        if os.path.exists(json_path):
            with open(json_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)
            
            # Extract or compute on-the-fly if missing (files from previous versions)
            spectral_class = metadata.get("spectral_class")
            feedback = metadata.get("feedback")
            spectral_metrics = metadata.get("spectral_metrics")
            spectrogram = metadata.get("spectrogram")
            pitch_contour = metadata.get("pitch_contour")
            energy_envelope = metadata.get("energy_envelope")
            
            if not spectral_class or not feedback or spectrogram is None:
                is_conf = metadata.get("is_confident", False)
                best_score = metadata.get("best_score", 0.0)
                zcr_val = metadata.get("zcr", 0)
                ste_val = metadata.get("ste", 0)
                best_kw = metadata.get("best_keyword", "vung_oi_mo_ra_vn")
                
                if is_conf:
                    spectral_class = "Access Granted"
                    feedback = "Xác thực thành công. Khóa đã mở!"
                    metrics_res = analyze_spectral_rejection(audio_data, 'mispronunciation', best_score, zcr_val, ste_val, best_kw)
                    spectral_metrics = metrics_res.get("metrics")
                    spectrogram = metrics_res.get("spectrogram")
                    pitch_contour = metrics_res.get("pitch_contour")
                    energy_envelope = metrics_res.get("energy_envelope")
                else:
                    reason_param = 'mispronunciation' if best_score >= 0.50 else 'incorrect_passphrase'
                    analysis_res = analyze_spectral_rejection(audio_data, reason_param, best_score, zcr_val, ste_val, best_kw)
                    spectral_class = analysis_res["spectral_class"]
                    feedback = analysis_res["feedback"]
                    spectral_metrics = analysis_res.get("metrics")
                    spectrogram = analysis_res.get("spectrogram")
                    pitch_contour = analysis_res.get("pitch_contour")
                    energy_envelope = analysis_res.get("energy_envelope")
            
            return {
                "filename": os.path.basename(resolved_path),
                "url": f"/inferences/{path}",
                "waveform": reduced_wave,
                "fft": reduced_fft,
                "scores": metadata.get("scores", {}),
                "best_keyword": metadata.get("best_keyword", ""),
                "best_score": metadata.get("best_score", 0.0),
                "zcr": metadata.get("zcr", 0),
                "ste": metadata.get("ste", 0),
                "is_confident": metadata.get("is_confident", False),
                "spectral_class": spectral_class,
                "feedback": feedback,
                "spectral_metrics": spectral_metrics,
                "spectrogram": spectrogram,
                "pitch_contour": pitch_contour,
                "energy_envelope": energy_envelope
            }
        else:
            filename = os.path.basename(resolved_path)
            name_without_ext = os.path.splitext(filename)[0]
            parts = name_without_ext.split("_")
            
            score = 0.0
            for p in parts:
                if p.startswith("score"):
                    try:
                        score = int(p.replace("score", "")) / 100.0
                    except:
                        pass
            
            kw = "unknown"
            for k in ["vung_oi_mo_ra_vn", "open_sesame_en", "sesam_oeffne_dich_de", "noise", "unknown"]:
                if k in name_without_ext:
                    kw = k
                    break
                    
            zcr_val = int(np.sum(np.abs(np.diff(np.sign(audio_data))) > 1))
            ste_val = int(np.mean(np.abs(audio_data)))
            
            scores = {
                'vung_oi_mo_ra_vn': 0.0,
                'open_sesame_en': 0.0,
                'sesam_oeffne_dich_de': 0.0,
                'noise': 0.0,
                'unknown': 0.0
            }
            if kw in scores:
                scores[kw] = score
            else:
                scores["unknown"] = score
                
            is_conf = score >= 0.85
            if is_conf:
                spectral_class = "Access Granted"
                feedback = "Xác thực thành công. Khóa đã mở!"
                metrics_res = analyze_spectral_rejection(audio_data, 'mispronunciation', score, zcr_val, ste_val, kw)
                spectral_metrics = metrics_res.get("metrics")
                spectrogram = metrics_res.get("spectrogram")
                pitch_contour = metrics_res.get("pitch_contour")
                energy_envelope = metrics_res.get("energy_envelope")
            else:
                reason_param = 'mispronunciation' if score >= 0.50 else 'incorrect_passphrase'
                analysis_res = analyze_spectral_rejection(audio_data, reason_param, score, zcr_val, ste_val, kw)
                spectral_class = analysis_res["spectral_class"]
                feedback = analysis_res["feedback"]
                spectral_metrics = analysis_res.get("metrics")
                spectrogram = analysis_res.get("spectrogram")
                pitch_contour = analysis_res.get("pitch_contour")
                energy_envelope = analysis_res.get("energy_envelope")
                
            return {
                "filename": filename,
                "url": f"/inferences/{path}",
                "waveform": reduced_wave,
                "fft": reduced_fft,
                "scores": scores,
                "best_keyword": kw,
                "best_score": score,
                "zcr": zcr_val,
                "ste": ste_val,
                "is_confident": is_conf,
                "spectral_class": spectral_class,
                "feedback": feedback,
                "spectral_metrics": spectral_metrics,
                "spectrogram": spectrogram,
                "pitch_contour": pitch_contour,
                "energy_envelope": energy_envelope
            }
            
    except Exception as e:
        return {"error": f"Failed to parse details: {e}"}

# Serve Frontend SPA
@app.get("/")
def get_home():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    index_path = os.path.join(current_dir, "static", "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse("<h3>Web Dashboard files not created yet!</h3>")

# Mount Static directory
static_dir_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
os.makedirs(static_dir_path, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir_path), name="static")

# Mount Reference templates directory
reference_dir_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reference")
os.makedirs(reference_dir_path, exist_ok=True)
app.mount("/reference", StaticFiles(directory=reference_dir_path), name="reference")

# Mount Inferences directory from project root
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
inferences_dir_path = os.path.join(project_root, "inferences")
os.makedirs(inferences_dir_path, exist_ok=True)
app.mount("/inferences", StaticFiles(directory=inferences_dir_path), name="inferences")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
