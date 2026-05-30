#!/usr/bin/env python3
import os
import wave
import json
import numpy as np

def read_wav_file(filepath):
    """Reads a 16-bit mono PCM WAV file and returns it as a numpy array."""
    if not os.path.exists(filepath):
        return None
    try:
        with wave.open(filepath, 'rb') as w:
            params = w.getparams()
            n_channels, sampwidth, framerate, n_frames = params[:4]
            if n_channels != 1 or sampwidth != 2:
                # Expect mono, 16-bit
                return None
            raw_data = w.readframes(n_frames)
            return np.frombuffer(raw_data, dtype=np.int16)
    except Exception:
        return None

def compute_spectrogram(audio_data, fs=16000, n_fft=512, hop_length=256):
    """Computes the linear magnitude spectrogram of audio_data."""
    n_samples = len(audio_data)
    n_frames = (n_samples - n_fft) // hop_length + 1
    if n_frames <= 0:
        return np.zeros((1, n_fft // 2 + 1))
    
    window = np.hanning(n_fft)
    spec = []
    for i in range(n_frames):
        start = i * hop_length
        frame = audio_data[start:start+n_fft] * window
        fft_frame = np.abs(np.fft.rfft(frame))
        spec.append(fft_frame)
    return np.array(spec)

def mel_filterbank(fs, n_fft, n_mels=26, min_freq=0, max_freq=8000):
    """Generates a Mel filterbank matrix."""
    mel_min = 2595 * np.log10(1 + min_freq / 700.0)
    mel_max = 2595 * np.log10(1 + max_freq / 700.0)
    mel_points = np.linspace(mel_min, mel_max, n_mels + 2)
    hz_points = 700.0 * (10**(mel_points / 2595.0) - 1.0)
    
    bins = np.floor((n_fft + 1) * hz_points / fs).astype(int)
    
    filters = np.zeros((n_mels, n_fft // 2 + 1))
    for m in range(1, n_mels + 1):
        f_m_minus = bins[m - 1]
        f_m = bins[m]
        f_m_plus = bins[m + 1]
        
        for k in range(f_m_minus, f_m):
            if f_m - f_m_minus > 0:
                filters[m - 1, k] = (k - f_m_minus) / (f_m - f_m_minus)
        for k in range(f_m, f_m_plus):
            if f_m_plus - f_m > 0:
                filters[m - 1, k] = (f_m_plus - k) / (f_m_plus - f_m)
    return filters

def compute_log_mel_spectrogram(audio_data, fs=16000, n_fft=512, hop_length=256, n_mels=26):
    """Computes log Mel-Spectrogram features for DTW alignment."""
    spec = compute_spectrogram(audio_data, fs, n_fft, hop_length)
    fb = mel_filterbank(fs, n_fft, n_mels, 0, fs // 2)
    mel_spec = np.dot(spec, fb.T)
    # Convert to decibels
    log_mel_spec = 20 * np.log10(mel_spec + 1e-6)
    return log_mel_spec

def estimate_pitch_frame(frame, fs=16000, min_f0=70, max_f0=450):
    """Estimates F0 (Pitch) using autocorrelation method for a single frame."""
    n = len(frame)
    frame = frame - np.mean(frame)
    std = np.std(frame)
    if std < 15.0:  # Silence threshold
        return 0.0
    
    r = np.correlate(frame, frame, mode='full')
    r = r[n-1:]  # Keep positive lags
    
    lag_min = int(fs / max_f0)
    lag_max = int(fs / min_f0)
    
    if lag_max >= len(r):
        lag_max = len(r) - 1
        
    search_r = r[lag_min:lag_max]
    if len(search_r) == 0:
        return 0.0
        
    peak_idx = np.argmax(search_r) + lag_min
    
    # Threshold for voicing detection
    if r[peak_idx] > 0.35 * r[0]:
        return float(fs / peak_idx)
    return 0.0

def compute_pitch_contour(audio_data, fs=16000, frame_size=512, hop_length=256):
    """Computes frame-by-frame pitch (F0 contour) and smooths it."""
    n_samples = len(audio_data)
    n_frames = (n_samples - frame_size) // hop_length + 1
    if n_frames <= 0:
        return []
    
    pitch = []
    for i in range(n_frames):
        start = i * hop_length
        frame = audio_data[start:start+frame_size]
        p = estimate_pitch_frame(frame, fs)
        pitch.append(p)
        
    # Simple median filtering to remove outliers
    smoothed_pitch = list(pitch)
    for i in range(1, len(pitch) - 1):
        if pitch[i] == 0 and pitch[i-1] > 0 and pitch[i+1] > 0:
            smoothed_pitch[i] = (pitch[i-1] + pitch[i+1]) / 2.0
            
    return smoothed_pitch

def compute_energy_envelope(audio_data, frame_size=512, hop_length=256):
    """Computes RMS Energy Envelope frame-by-frame (raw scale, not normalized)."""
    n_samples = len(audio_data)
    n_frames = (n_samples - frame_size) // hop_length + 1
    if n_frames <= 0:
        return []
        
    energy = []
    for i in range(n_frames):
        start = i * hop_length
        frame = audio_data[start:start+frame_size].astype(np.float32)
        rms = np.sqrt(np.mean(frame**2) + 1e-6)
        energy.append(float(rms))
        
    return energy

def compute_dtw(x, y):
    """Computes Dynamic Time Warping (DTW) distance and alignment path."""
    n, f_dim = x.shape
    m, _ = y.shape
    
    # Distance matrix (Euclidean)
    dist = np.zeros((n, m))
    for i in range(n):
        for j in range(m):
            dist[i, j] = np.linalg.norm(x[i] - y[j])
            
    cost = np.ones((n, m)) * float('inf')
    cost[0, 0] = dist[0, 0]
    
    for i in range(1, n):
        cost[i, 0] = cost[i-1, 0] + dist[i, 0]
    for j in range(1, m):
        cost[0, j] = cost[0, j-1] + dist[0, j]
        
    for i in range(1, n):
        for j in range(1, m):
            cost[i, j] = dist[i, j] + min(cost[i-1, j], cost[i, j-1], cost[i-1, j-1])
            
    # Backtrack path
    path = []
    i, j = n - 1, m - 1
    path.append((i, j))
    while i > 0 or j > 0:
        if i == 0:
            j -= 1
        elif j == 0:
            i -= 1
        else:
            steps = [cost[i-1, j], cost[i, j-1], cost[i-1, j-1]]
            best_step = np.argmin(steps)
            if best_step == 0:
                i -= 1
            elif best_step == 1:
                j -= 1
            else:
                i -= 1
                j -= 1
        path.append((i, j))
    path.reverse()
    
    norm_distance = float(cost[n-1, m-1] / len(path))
    return norm_distance, path, dist

def downsample_matrix(matrix, target_rows=40, target_cols=60):
    """Downsamples a 2D matrix (spectrogram) to target dimensions for light transmission."""
    h, w = matrix.shape
    row_indices = np.linspace(0, h - 1, target_rows).astype(int)
    col_indices = np.linspace(0, w - 1, target_cols).astype(int)
    
    # Downsample
    resized = matrix[row_indices, :]
    resized = resized[:, col_indices]
    return resized.tolist()

def analyze_spectral_rejection(audio_data, reason, confidence, zcr, ste, keyword='vung_oi_mo_ra_vn'):
    """
    Performs hardware-aware acoustic analysis, estimates Pitch and Energy, 
    and applies DTW matching with pre-recorded reference templates.
    """
    fallback_metrics = {
        "low_mid_ratio": 0.0,
        "speech_ratio": 0.0,
        "high_ratio": 0.0,
        "flatness": 0.0,
        "speech_dominance": 0.0,
        "dtw_score": 0,
        "dtw_syllables": []
    }

    # 1. Fallback if no audio data is available
    if len(audio_data) == 0:
        if reason == "noise":
            if ste < 300:
                return {
                    "spectral_class": "Silence / Low Signal",
                    "feedback": "Không phát hiện thấy giọng nói. Hãy nói to hơn hoặc di chuyển lại gần micro hơn.",
                    "metrics": fallback_metrics
                }
            else:
                return {
                    "spectral_class": "Ambient Noise",
                    "feedback": "Phát hiện tiếng ồn nền lớn. Vui lòng nói sát micro hơn để lọc bớt nhiễu.",
                    "metrics": fallback_metrics
                }
        elif reason == "incorrect_passphrase":
            return {
                "spectral_class": "Incorrect Passphrase",
                "feedback": "Phát hiện giọng nói nhưng sai mật khẩu. Vui lòng đọc chính xác từ khóa: 'Vừng ơi mở ra' hoặc 'Open Sesame'.",
                "metrics": fallback_metrics
            }
        else:
            return {
                "spectral_class": "Uncertain Match",
                "feedback": "Không nhận diện được từ khóa. Vui lòng đọc rõ ràng lại.",
                "metrics": fallback_metrics
            }

    if not isinstance(audio_data, np.ndarray):
        audio_data = np.array(audio_data, dtype=np.int16)

    try:
        # 2. Spectral analysis & narrow-band calculations
        fft_vals = np.abs(np.fft.rfft(audio_data))
        fft_freqs = np.fft.rfftfreq(len(audio_data), d=1/16000)
        
        # Crop frequency bands:
        # Low-Mid (150 - 300 Hz) due to High-Pass Filter cutting 0-150Hz
        # Speech band (300 Hz - 4000 Hz)
        # High band (4000 Hz - 8000 Hz)
        low_mid_band = fft_vals[(fft_freqs >= 150) & (fft_freqs < 300)]
        speech_band = fft_vals[(fft_freqs >= 300) & (fft_freqs <= 4000)]
        high_band = fft_vals[fft_freqs > 4000]
        
        sum_low = np.sum(low_mid_band)
        sum_speech = np.sum(speech_band)
        sum_high = np.sum(high_band)
        total_sum = sum_low + sum_speech + sum_high
        
        low_ratio = sum_low / total_sum if total_sum > 0 else 0.0
        speech_ratio = sum_speech / total_sum if total_sum > 0 else 0.0
        high_ratio = sum_high / total_sum if total_sum > 0 else 0.0
        
        # Calculate Speech Dominance
        speech_dominance = sum_speech / total_sum if total_sum > 0 else 0.0
        
        # Narrow-band Flatness: restrict calculation strictly to 300Hz - 3000Hz (voice core)
        voice_fft = fft_vals[(fft_freqs >= 300) & (fft_freqs <= 3000)]
        if len(voice_fft) > 0:
            safe_fft = voice_fft + 1e-6
            flatness = float(np.exp(np.mean(np.log(safe_fft))) / np.mean(safe_fft))
        else:
            flatness = 0.0
            
        # 3. Dynamic Pitch Tracking & Energy Envelope
        pitch_contour = compute_pitch_contour(audio_data)
        energy_envelope = compute_energy_envelope(audio_data)
        
        # 4. Generate Spectrogram Matrix
        linear_spec = compute_spectrogram(audio_data) # (frames, 257)
        
        # Logarithmic frequency spacing (80Hz to 5000Hz)
        f_min = 80.0
        f_max = 5000.0
        target_rows = 40
        n_fft = 512
        fs = 16000
        
        # Calculate log-spaced frequency bins
        log_freqs = f_min * (f_max / f_min) ** (np.arange(target_rows) / (target_rows - 1))
        bin_indices = log_freqs * n_fft / fs  # float indices
        
        # Interpolate along the frequency axis for each frame
        log_spaced_spec = []
        for frame in linear_spec:
            row_vals = []
            for idx in bin_indices:
                idx_low = int(np.floor(idx))
                idx_high = min(int(np.ceil(idx)), len(frame) - 1)
                alpha = idx - idx_low
                val = (1.0 - alpha) * frame[idx_low] + alpha * frame[idx_high]
                row_vals.append(val)
            log_spaced_spec.append(row_vals)
        log_spaced_spec = np.array(log_spaced_spec) # shape: (frames, 40)
        
        # Convert to dB
        log_spec = 20 * np.log10(log_spaced_spec + 1e-6)
        
        # Dynamic normalization for spectrogram visualization
        max_db = np.max(log_spec)
        min_db = max_db - 55.0  # 55 dB dynamic range
        log_spec_norm = np.clip((log_spec - min_db) / (max_db - min_db + 1e-6), 0.0, 1.0)
        
        # Transpose so rows = frequency bins (40), cols = time frames, then downsample to 40x60
        spectrogram_data = downsample_matrix(log_spec_norm.T, 40, 60)
        
        # 5. DTW Voice Template Comparison
        # Look for reference WAV files
        current_dir = os.path.dirname(os.path.abspath(__file__))
        if "vung_oi_mo_ra_vn" in keyword:
            ref_filename = "vung_oi_mo_ra_vn.wav"
        elif "open_sesame_en" in keyword:
            ref_filename = "open_sesame_en.wav"
        else:
            ref_filename = "sesam_oeffne_dich_de.wav"
        ref_path = os.path.join(current_dir, "reference", ref_filename)
        
        ref_audio = read_wav_file(ref_path)
        dtw_score = 0
        dtw_syllables = []
        
        if ref_audio is not None:
            # Extract log-Mel spectrogram features (26 bands) for both files
            test_mels = compute_log_mel_spectrogram(audio_data)
            ref_mels = compute_log_mel_spectrogram(ref_audio)
            
            # Run DTW
            norm_dist, path, _ = compute_dtw(test_mels, ref_mels)
            
            # Map distance to similarity score: typical distance ranges from 5.0 to 25.0
            # Normalize so that distance <= 8.0 is 100% and >= 22.0 is 0%
            raw_score = 100.0 - ((norm_dist - 8.0) / (22.0 - 8.0)) * 100.0
            dtw_score = int(max(0.0, min(100.0, raw_score)))
            
            # Syllable Segmentation Setup (Ref timestamps based on sample length M frames)
            # Syllables boundaries in reference audio:
            M = ref_mels.shape[0]
            if "vung_oi_mo_ra_vn" in keyword:
                # "Vừng" [0-25%], "ơi" [25-50%], "mở" [50-72%], "ra" [72-100%]
                syllable_definitions = [
                    {"name": "Vừng", "start": 0.0, "end": 0.25},
                    {"name": "ơi", "start": 0.25, "end": 0.50},
                    {"name": "mở", "start": 0.50, "end": 0.72},
                    {"name": "ra", "start": 0.72, "end": 1.00}
                ]
            elif "open_sesame_en" in keyword:
                # "Open" [0-40%], "Se-" [40-65%], "-sa-" [65-80%], "-me" [80-100%]
                syllable_definitions = [
                    {"name": "Open", "start": 0.0, "end": 0.40},
                    {"name": "Se-", "start": 0.40, "end": 0.65},
                    {"name": "-sa-", "start": 0.65, "end": 0.80},
                    {"name": "-me", "start": 0.80, "end": 1.00}
                ]
            else:
                # German syllables: "Sesam" [0-40%], "öffne" [40-70%], "dich" [70-100%]
                syllable_definitions = [
                    {"name": "Sesam", "start": 0.0, "end": 0.40},
                    {"name": "öffne", "start": 0.40, "end": 0.70},
                    {"name": "dich", "start": 0.70, "end": 1.00}
                ]
                
            # Map path tuples (test_frame, ref_frame) to calculate segment-wise statistics
            for syl in syllable_definitions:
                s_ref_start = int(syl["start"] * M)
                s_ref_end = int(syl["end"] * M)
                
                # Gather all test frames matching this reference segment
                matched_test_frames = [p[0] for p in path if s_ref_start <= p[1] < s_ref_end]
                
                if len(matched_test_frames) > 0:
                    # Calculate segment cost
                    seg_distances = []
                    for t_idx, r_idx in path:
                        if s_ref_start <= r_idx < s_ref_end:
                            seg_distances.append(np.linalg.norm(test_mels[t_idx] - ref_mels[r_idx]))
                            
                    avg_seg_dist = np.mean(seg_distances)
                    seg_raw_score = 100.0 - ((avg_seg_dist - 8.0) / (22.0 - 8.0)) * 100.0
                    seg_score = int(max(0.0, min(100.0, seg_raw_score)))
                else:
                    seg_score = 0
                    
                dtw_syllables.append({
                    "name": syl["name"],
                    "score": seg_score
                })
        
        # 6. Combined classification diagnostic rules
        metrics = {
            "low_mid_ratio": float(low_ratio),
            "speech_ratio": float(speech_ratio),
            "high_ratio": float(high_ratio),
            "flatness": float(flatness),
            "speech_dominance": float(speech_dominance),
            "dtw_score": dtw_score,
            "dtw_syllables": dtw_syllables
        }
        
        # Extended diagnostics logic:
        # A high narrow-band flatness means no harmonic structure (noisy/hiss environment)
        if flatness > 0.40 and speech_dominance < 0.35:
            spectral_class = "White Noise / Hiss"
            feedback = "Không phát hiện tiếng người. Chỉ thấy tiếng rít tần số cao hoặc gió rít mạnh. Hãy di chuyển ra vùng yên tĩnh."
        elif speech_dominance < 0.30 and ste > 300:
            spectral_class = "Environmental Hum / Noise"
            feedback = "Phát hiện tiếng ù cơ học hoặc tiếng ồn tạp nền quá lớn. Không nhận dạng được giọng nói."
        elif reason == "mispronunciation":
            # Pronunciation details
            poor_syllables = [s["name"] for s in dtw_syllables if s["score"] < 70]
            
            if dtw_score >= 82:
                spectral_class = "Near-match Speech"
                feedback = f"Độ khớp rất cao ({dtw_score}%). Tuy nhiên, độ tin cậy từ MCU mới đạt {int(confidence*100)}%, chưa đủ mở khóa (yêu cầu 85%). Hãy nói rõ ràng hơn một chút."
            elif len(poor_syllables) > 0:
                syl_str = ", ".join([f"'{s}'" for s in poor_syllables])
                spectral_class = "Mismatched Syllables"
                feedback = f"Từ khóa bị phát âm sai hoặc chưa rõ ở từ: {syl_str}. Vui lòng đọc to, chuẩn xác cả cụm từ khóa."
            else:
                spectral_class = "Near-match Speech"
                feedback = f"Độ khớp trung bình ({dtw_score}%). Giọng đọc hơi mờ hoặc thiếu hơi. Hãy phát âm rõ các âm gió/phụ âm."
        elif reason == "incorrect_passphrase":
            spectral_class = "Incorrect Passphrase"
            feedback = f"Đọc sai mật khẩu hoàn toàn (Độ tương đồng chỉ {dtw_score}%). Vui lòng phát âm đúng từ khóa: 'Vừng ơi mở ra' hoặc 'Open Sesame'."
        else:
            if speech_dominance > 0.50:
                spectral_class = "Speech Mismatch"
                feedback = "Nhận dạng được giọng nói nhưng nội dung hoàn toàn không khớp với từ khóa mở cửa."
            else:
                spectral_class = "Uncertain Noise"
                feedback = "Tín hiệu âm thanh không sạch, bị lấp bởi tiếng ồn. Vui lòng nói to hơn."
                
        return {
            "spectral_class": spectral_class,
            "feedback": feedback,
            "metrics": metrics,
            "spectrogram": spectrogram_data,
            "pitch_contour": pitch_contour,
            "energy_envelope": energy_envelope
        }
        
    except Exception as e:
        return {
            "spectral_class": "Analysis Error",
            "feedback": f"Không thể phân tích phổ chi tiết: {e}. Vui lòng thử lại.",
            "metrics": fallback_metrics
        }
