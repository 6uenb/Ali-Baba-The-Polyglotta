"""
collect_audio.py — Thu âm dataset từ STM32 qua USB CDC  v2.1
=============================================================
Công dụng: Ghi lại các mẫu âm thanh có nhãn từ microphone MP45DT02 trên
           STM32F407 qua USB CDC (PCM int16, 16kHz), lưu thành .wav, phát
           lại ngay để kiểm tra chất lượng.

Dataset — 4 class:
  vung_oi_mo_ra_vn  "Vừng ơi mở ra"      80 mẫu  (8 tổ hợp biến thể × 10)
  open_sesame_en    "Open Sesame"         80 mẫu  (8 tổ hợp biến thể × 10)
  noise             môi trường / quạt     70 mẫu
  unknown           nói thường / từ khác  160 mẫu

Biến thể keyword: delay(d0=nói ngay / d1=đếm 1s)
               × speed(norm=bình thường / slow=chậm)
               × dist(5cm / 15cm)
               = 2 × 2 × 2 = 8 tổ hợp, mục tiêu 10 mẫu/tổ hợp

Tên file keyword : YYYYMMDD_HHMMSS_<delay>_<speed>_<dist>.wav
Tên file phụ     : YYYYMMDD_HHMMSS_<type>.wav

Cách dùng:
    python collect_audio.py
"""

import serial
import serial.tools.list_ports
import numpy as np
import scipy.io.wavfile as wavfile
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('TkAgg') if 'TkAgg' in matplotlib.rcsetup.all_backends else None
import subprocess
import shutil
import os
import time
from datetime import datetime

# ─────────────────────── Cấu hình cơ bản ────────────────────────────
SAMPLE_RATE      = 16000   # Hz — phải khớp với config board
BAUD             = 115200
DATASET_DIR      = "dataset"

DURATION_KEYWORD = 2.5     # s — cửa sổ ghi âm cho keyword (khớp ring buffer 2.5s)
DURATION_NOISE   = 2.5     # s — cửa sổ ghi âm cho noise/unknown

SAMPLES_PER_VAR  = 10      # mục tiêu số mẫu mỗi tổ hợp biến thể

# ─────────────────────── Labels & class info ─────────────────────────
LABELS = {
    "1": "vung_oi_mo_ra_vn",
    "2": "open_sesame_en",
    "3": "sesam_oeffne_dich_de",
    "4": "noise",
    "5": "unknown",
}

IS_KEYWORD = {"vung_oi_mo_ra_vn", "open_sesame_en", "sesam_oeffne_dich_de"}

KEYWORD_PHRASE = {
    "vung_oi_mo_ra_vn": "Vừng ơi mở ra",
    "open_sesame_en": "Open Sesame",
    "sesam_oeffne_dich_de": "Sesam öffne dich",
}

# ─────────────────────── Biến thể cho keyword class ──────────────────
# ─────────────────────── Biến thể cho keyword class ──────────────────
# Bản đầy đủ (Full): 80 mẫu (dành cho VN và EN)
SOURCES_FULL = [
    ("human1", "Người thật 1", 30),
    ("tts1",   "TTS Giọng 1",   5),
    ("tts2",   "TTS Giọng 2",   5),
    ("tts3",   "TTS Giọng 3",   5),
    ("tts4",   "TTS Giọng 4",   5),
    ("tts5",   "TTS Giọng 5",   5),
    ("tts6",   "TTS Giọng 6",   5),
    ("tts7",   "TTS Giọng 7",   5),
    ("tts8",   "TTS Giọng 8",   5),
    ("tts9",   "TTS Giọng 9",   5),
    ("tts10",  "TTS Giọng 10",  5),
]

# Bản rút gọn (Mini): 50 mẫu (dành cho DE và các tiếng mở rộng sau này)
SOURCES_MINI = [
    ("human1mini", "Người thật 1 (Mini)", 20),
    ("tts1mini",   "TTS Giọng 1 (Mini)",   5),
    ("tts2mini",   "TTS Giọng 2 (Mini)",   5),
    ("tts3mini",   "TTS Giọng 3 (Mini)",   5),
    ("tts4mini",   "TTS Giọng 4 (Mini)",   5),
    ("tts5mini",   "TTS Giọng 5 (Mini)",   5),
    ("tts6mini",   "TTS Giọng 6 (Mini)",   5),
]

def get_sources_for_label(label):
    if label == "sesam_oeffne_dich_de":
        return SOURCES_MINI
    return SOURCES_FULL

TARGETS = {
    "vung_oi_mo_ra_vn":     sum(src[2] for src in SOURCES_FULL), # 80 mẫu
    "open_sesame_en":       sum(src[2] for src in SOURCES_FULL), # 80 mẫu
    "sesam_oeffne_dich_de": sum(src[2] for src in SOURCES_MINI), # 50 mẫu
    "noise":                70,
    "unknown":              160,
}

# ─────────────────────── Sub-types cho Noise và Unknown ───────────────
NOISE_TYPES = {
    "e": ("env",     "Tiếng ồn môi trường chung (máy tính, phòng...)"),
    "f": ("fan",     "Tiếng quạt / điều hòa"),
    "s": ("silence", "Không gian yên tĩnh / im lặng"),
}

UNKNOWN_TYPES = {
    "s": ("speech",  "Nói chuyện tự do (tiếng Việt/Anh thông thường)"),
    "x": ("similar", "Phát âm gần giống keyword hoặc từ biến thể sai"),
}


# ══════════════════════════════════════════════════════════════════════
#  TÌM CỔNG STM32
# ══════════════════════════════════════════════════════════════════════
def find_stm32_port():
    """Tự động tìm cổng STM32 Virtual COM Port (VID:0x0483, PID:0x5740)."""
    ports = list(serial.tools.list_ports.comports())
    stm32 = [p.device for p in ports if p.vid == 0x0483 and p.pid == 0x5740]

    if len(stm32) == 1:
        return stm32[0]
    elif len(stm32) > 1:
        print("Tìm thấy nhiều cổng STM32 VCP:")
        for i, p in enumerate(stm32):
            print(f"  {i+1}. {p}")
        choice = input("Chọn số: ").strip()
        try:
            return stm32[int(choice) - 1]
        except Exception:
            return stm32[0]

    # Fallback: tìm ttyACM1
    acm1 = [p.device for p in ports if "ttyACM1" in p.device]
    if acm1:
        print(f"Không nhận diện tự động. Thử: {acm1[0]}")
        return acm1[0]

    print("❌ Không tìm thấy cổng STM32. Kiểm tra USB OTG.")
    return None


# ══════════════════════════════════════════════════════════════════════
#  ĐẾM MẪU
# ══════════════════════════════════════════════════════════════════════
def count_samples(label):
    """Đếm tổng số file .wav trong thư mục của label."""
    folder = os.path.join(DATASET_DIR, label)
    if not os.path.exists(folder):
        return 0
    return len([f for f in os.listdir(folder) if f.endswith(".wav")])


def count_by_variation(label):
    """
    Đếm số mẫu theo từng nguồn phát cho keyword class.
    
    Parses tên file theo định dạng:
        YYYYMMDD_HHMMSS_<source>.wav
    """
    sources_list = get_sources_for_label(label)
    counts = {src[0]: 0 for src in sources_list}
    folder = os.path.join(DATASET_DIR, label)
    if not os.path.exists(folder):
        return counts
    for fname in os.listdir(folder):
        if not fname.endswith(".wav"):
            continue
        parts = fname[:-4].split("_")   # strip .wav then split by _
        if len(parts) >= 3:
            key = parts[2]
            if key in counts:
                counts[key] += 1
    return counts


# ══════════════════════════════════════════════════════════════════════
#  HIỂN THỊ TIẾN ĐỘ
# ══════════════════════════════════════════════════════════════════════
def print_progress():
    """Bảng tổng tiến độ cho tất cả 4 class."""
    W = 62
    print("\n" + "═" * W)
    print(f"  {'#':<3} {'CLASS':<18} {'KEYWORD':<18} {'ĐÃ THU':>6} {'TARGET':>6} {'%':>4}")
    print("─" * W)
    for key, label in LABELS.items():
        phrase  = KEYWORD_PHRASE.get(label, "—")
        current = count_samples(label)
        target  = TARGETS[label]
        pct     = int(100 * current / target) if target > 0 else 0
        done    = " ✅" if current >= target else ""
        print(f"  [{key}] {label:<18} {phrase:<18} {current:>5}/{target:<5} {pct:>3}%{done}")
    total_done = sum(count_samples(l) for l in LABELS.values())
    total_tgt  = sum(TARGETS.values())
    print("═" * W)
    print(f"  Tổng dataset: {total_done}/{total_tgt} mẫu")


def print_variation_table(label):
    """Bảng tiến độ theo các nguồn giọng phát cho một keyword class."""
    sources_list = get_sources_for_label(label)
    counts = count_by_variation(label)
    phrase = KEYWORD_PHRASE.get(label, "")
    print(f"\n  📊 [{label}]  \"{phrase}\"")
    print(f"  {'#':<4} {'Nguồn giọng phát':<25} {'Đã thu':>8} / {'Mục tiêu':<8}")
    print("  " + "─" * 46)
    for idx, (src_tag, src_lbl, target_val) in enumerate(sources_list, 1):
        cnt  = counts.get(src_tag, 0)
        mark = " ✅" if cnt >= target_val else ""
        print(f"  {idx:<4} {src_lbl:<25} {cnt:>8} / {target_val:<8}{mark}")
    total  = sum(counts.values())
    target = TARGETS[label]
    print(f"\n  Tổng class: {total}/{target}")


# ══════════════════════════════════════════════════════════════════════
#  SERIAL HELPERS
# ══════════════════════════════════════════════════════════════════════
def reconnect_serial(port, baud, retries=10, delay_s=1.0):
    """Thử kết nối lại serial sau khi board reset / USB CDC mất."""
    print("\n  ⚠ Cổng serial bị ngắt. Đang thử kết nối lại...")
    for attempt in range(1, retries + 1):
        time.sleep(delay_s)
        try:
            s = serial.Serial(port, baud, timeout=3)
            print(f"  ✓ Kết nối lại thành công (lần {attempt})")
            return s
        except Exception:
            print(f"  ... thử {attempt}/{retries}", end="\r")
    print("\n  ❌ Không thể kết nối lại. Kiểm tra board.")
    return None


def record_from_board(ser, duration):
    """
    Ghi âm `duration` giây từ board.
    
    Trả về np.ndarray int16 hoặc None nếu có lỗi I/O.
    """
    total_bytes = int(SAMPLE_RATE * duration) * 2   # int16 = 2 bytes/sample
    raw = bytearray()
    try:
        while len(raw) < total_bytes:
            chunk = ser.read(min(total_bytes - len(raw), 512))
            if not chunk:
                raise serial.SerialException("Read timeout — board có thể đã reset")
            raw.extend(chunk)
    except (serial.SerialException, OSError) as e:
        print(f"\n  ⚠ Lỗi serial: {e}")
        return None
    return np.frombuffer(bytes(raw[:total_bytes]), dtype=np.int16)


# ══════════════════════════════════════════════════════════════════════
#  LƯU FILE .WAV
# ══════════════════════════════════════════════════════════════════════
def save_wav(pcm, label, tag=""):
    """
    Lưu PCM int16 thành .wav trong dataset/<label>/.
    Tên file: YYYYMMDD_HHMMSS[_tag].wav
    """
    folder = os.path.join(DATASET_DIR, label)
    os.makedirs(folder, exist_ok=True)
    ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
    name = f"{ts}_{tag}.wav" if tag else f"{ts}.wav"
    path = os.path.join(folder, name)
    # Tránh trùng tên
    counter = 1
    while os.path.exists(path):
        stem = f"{ts}_{tag}_{counter}" if tag else f"{ts}_{counter}"
        path = os.path.join(folder, f"{stem}.wav")
        counter += 1
    wavfile.write(path, SAMPLE_RATE, pcm)
    return path


# ══════════════════════════════════════════════════════════════════════
#  WAVEFORM & PLAYBACK
# ══════════════════════════════════════════════════════════════════════
def show_waveform(pcm, label="", block=False):
    """Vẽ waveform với dark theme. block=False: không chặn chương trình."""
    plt.close('all')
    duration_s = len(pcm) / SAMPLE_RATE
    t = np.linspace(0, duration_s, len(pcm))

    fig, ax = plt.subplots(figsize=(9, 3))
    fig.patch.set_facecolor('#1e1e2e')
    ax.set_facecolor('#1e1e2e')
    ax.plot(t, pcm, color='#89b4fa', linewidth=0.7)
    ax.axhline(0, color='#585b70', linewidth=0.5)
    ax.set_xlim(0, duration_s)
    ax.set_ylim(-32768, 32767)
    ax.set_xlabel('Time (s)', color='#cdd6f4')
    ax.set_ylabel('Amplitude', color='#cdd6f4')
    ax.set_title(f'Waveform — {label}  ({SAMPLE_RATE} Hz, {duration_s:.1f}s)',
                 color='#cdd6f4', fontsize=11)
    ax.tick_params(colors='#6c7086')
    for spine in ax.spines.values():
        spine.set_edgecolor('#313244')
    plt.tight_layout()
    plt.show(block=block)
    if not block:
        plt.pause(0.1)


def playback(pcm, label=""):
    """Phát lại PCM qua ALSA (aplay) đồng thời hiển thị waveform."""
    show_waveform(pcm, label=label, block=False)
    try:
        proc = subprocess.Popen(
            ['aplay', '-r', str(SAMPLE_RATE), '-f', 'S16_LE', '-c', '1', '-'],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        proc.stdin.write(pcm.tobytes())
        proc.stdin.close()
        
        # Thay vì proc.wait() chặn luồng chính làm giao diện bị đóng băng trắng xóa:
        # Ta dùng plt.pause() để vừa cập nhật sự kiện giao diện vừa đợi tiến trình phát nhạc kết thúc
        duration_s = len(pcm) / SAMPLE_RATE
        t_start = time.time()
        while proc.poll() is None:
            plt.pause(0.05)
            if time.time() - t_start > duration_s + 1.0:
                proc.terminate()
                break
    except FileNotFoundError:
        print("  ⚠ Không tìm thấy 'aplay'. Cài: sudo apt install alsa-utils")
    except Exception as e:
        print(f"  ⚠ Lỗi phát lại: {e}")
    plt.close('all')


# ══════════════════════════════════════════════════════════════════════
#  COUNTDOWN
# ══════════════════════════════════════════════════════════════════════
def countdown(seconds):
    """Đếm ngược `seconds` giây, in ra màn hình, kết thúc bằng tín hiệu NÓI NGAY."""
    for i in range(seconds, 0, -1):
        print(f"  ⏳ {i}s...", end="   \r", flush=True)
        time.sleep(1)
    print("  🎙 NÓI NGAY!              ", flush=True)


# ══════════════════════════════════════════════════════════════════════
#  DỌN DẸP FOLDER CŨ
# ══════════════════════════════════════════════════════════════════════
def cleanup_old_folders():
    """Xóa các thư mục dataset không thuộc schema hiện tại."""
    if not os.path.exists(DATASET_DIR):
        return
    valid   = set(LABELS.values())
    removed = []
    for d in os.listdir(DATASET_DIR):
        p = os.path.join(DATASET_DIR, d)
        if os.path.isdir(p) and d not in valid:
            shutil.rmtree(p)
            removed.append(d)
    if removed:
        print(f"  🗑 Đã xóa folder cũ: {', '.join(removed)}")
    else:
        print("  ✓ Không có folder cũ cần xóa.")


# ══════════════════════════════════════════════════════════════════════
#  MENU CHỌN LABEL
# ══════════════════════════════════════════════════════════════════════
def select_label():
    print("\nChọn class để thu âm:")
    for key, label in LABELS.items():
        phrase  = KEYWORD_PHRASE.get(label, "")
        current = count_samples(label)
        target  = TARGETS[label]
        phrase_str = f"  \"{phrase}\"" if phrase else ""
        done_str   = " ✅" if current >= target else ""
        print(f"  [{key}] {label}{phrase_str}  ({current}/{target}){done_str}")
    print("  [q] Thoát")
    choice = input("\nNhập lựa chọn: ").strip().lower()
    if choice == "q":
        return None
    return LABELS.get(choice)


# ══════════════════════════════════════════════════════════════════════
#  VÒNG LẶP THU ÂM
# ══════════════════════════════════════════════════════════════════════
def recording_loop(ser_ref, label, port):
    """
    Vòng lặp thu từng mẫu cho một label.
    """
    is_kw    = label in IS_KEYWORD
    duration = DURATION_KEYWORD if is_kw else DURATION_NOISE
    phrase   = KEYWORD_PHRASE.get(label, "")

    sources_list = get_sources_for_label(label) if is_kw else []
    n_sources = len(sources_list)

    print(f"\n{'═'*58}")
    print(f"  Class: {label}")
    if phrase:
        print(f"  Keyword: \"{phrase}\"")
    print(f"  Mỗi mẫu: {duration}s | {SAMPLE_RATE}Hz")
    if is_kw:
        print(f"  Điều hướng: số 1–{n_sources} (chọn nguồn phát) | [b] quay về menu")
    else:
        print("  Điều hướng: chọn loại nhãn phụ tương ứng | [b] quay về menu")
    print(f"{'═'*58}")

    while True:
        # ── Chọn nguồn phát (keyword) hoặc loại noise / unknown ──────────────────
        if is_kw:
            print_variation_table(label)
            raw = input(f"\n  Chọn nguồn # (1–{n_sources}) hoặc [b] quay về: ").strip().lower()
            if raw == "b":
                break
            try:
                idx = int(raw) - 1
                if not (0 <= idx < n_sources):
                    raise ValueError
            except ValueError:
                print(f"  ⚠ Nhập số 1–{n_sources} hoặc 'b'.")
                continue

            src_tag, src_lbl, target_val = sources_list[idx]
            print(f"\n  ✔ Chọn nguồn: [{src_lbl}] (Mục tiêu: {target_val} mẫu)")
            print(f"  → Nói \"{phrase}\" bằng giọng [{src_lbl}]")

        else:
            current = count_samples(label)
            target  = TARGETS[label]
            pct     = int(100 * current / target) if target else 0
            done    = " ✅" if current >= target else ""
            print(f"\n  [{label}] {current}/{target} ({pct}%){done}")
            
            # Chọn loại nhãn tương ứng tùy theo label là noise hay unknown
            types_dict = NOISE_TYPES if label == "noise" else UNKNOWN_TYPES
            print(f"  Loại mẫu {label}:")
            for k, (_, desc) in types_dict.items():
                print(f"    [{k}] {desc}")
            raw = input("  Chọn ([phím tắt] hoặc [b] quay về): ").strip().lower()
            if raw == "b":
                break
            if raw not in types_dict:
                print("  ⚠ Chọn phím tương ứng trong danh sách.")
                continue
            sub_tag  = types_dict[raw][0]
            sub_desc = types_dict[raw][1]
            print(f"  → {sub_desc}")

        # ── Bắt đầu thu ──────────────────────────────────────────────
        input("  [Enter] bắt đầu thu...")
        print(f"  🎙 Thu {duration}s — NÓI NGAY!", flush=True)

        # Flush buffer: đảm bảo capture audio từ thời điểm này
        try:
            ser_ref[0].reset_input_buffer()
        except Exception:
            pass

        pcm = record_from_board(ser_ref[0], duration)

        if pcm is None:
            new_ser = reconnect_serial(port, BAUD)
            if new_ser is None:
                return False
            ser_ref[0] = new_ser
            print("  → Đã kết nối lại. Bấm Enter để thu tiếp.")
            continue

        # ── Phát lại ─────────────────────────────────────────────────
        print("  ✓ Thu xong. Đang phát lại...")
        playback(pcm, label=label)

        # ── Quyết định giữ / bỏ ──────────────────────────────────────
        decision = input("  Giữ? [Enter/k=giữ | r=bỏ | p=phát lại]: ").strip().lower()
        while decision == "p":
            playback(pcm, label=label)
            decision = input("  Giữ? [Enter/k=giữ | r=bỏ]: ").strip().lower()

        if decision in ("", "k", "y"):
            tag = src_tag if is_kw else sub_tag
            fp  = save_wav(pcm, label, tag=tag)
            print(f"  💾 Đã lưu: {fp}")
        else:
            print("  🗑 Đã bỏ qua.")

    return True


# ══════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════
def main():
    print("\n" + "═" * 58)
    print("  Opensesame — Data Collection Tool  v2.1")
    print("  STM32F407 MP45DT02 → USB CDC → .wav")
    print("  5 class | 3 keyword | noise | unknown")
    print("═" * 58)

    # ── Dọn dẹp folder dataset cũ (nếu có) ──────────────────────────
    if os.path.exists(DATASET_DIR):
        valid    = set(LABELS.values())
        old_dirs = [d for d in os.listdir(DATASET_DIR)
                    if os.path.isdir(os.path.join(DATASET_DIR, d)) and d not in valid]
        if old_dirs:
            print(f"\n  Phát hiện folder dataset cũ không thuộc schema: {old_dirs}")
            ans = input("  Xóa tất cả folder cũ này? [y/N]: ").strip().lower()
            if ans == "y":
                cleanup_old_folders()

    # ── Kết nối serial ───────────────────────────────────────────────
    port = find_stm32_port()
    if not port:
        return

    try:
        ser = serial.Serial(port, BAUD, timeout=3)
        print(f"  ✓ Kết nối: {port}")
    except Exception as e:
        print(f"  ❌ Không mở được {port}: {e}")
        print(f"  → Thử: sudo chmod 666 {port}")
        return

    ser_ref = [ser]   # list để recording_loop có thể cập nhật khi reconnect

    # ── Vòng lặp chính ───────────────────────────────────────────────
    try:
        while True:
            print_progress()
            label = select_label()
            if label is None:
                print("\n  Thoát. Tổng kết:")
                print_progress()
                break
            ok = recording_loop(ser_ref, label, port)
            if not ok:
                print("  ❌ Lỗi nghiêm trọng, không thể tiếp tục.")
                break
    except KeyboardInterrupt:
        print("\n\n  Dừng (Ctrl+C).")
    finally:
        try:
            ser_ref[0].close()
        except Exception:
            pass
        print("  Đã đóng cổng serial.")


if __name__ == "__main__":
    main()
