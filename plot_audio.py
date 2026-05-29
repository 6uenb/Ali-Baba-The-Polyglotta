import serial
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.animation import FuncAnimation
from scipy import signal
import serial.tools.list_ports

# ─── Cấu hình ────────────────────────────────────────────────────────────────
BAUD            = 115200
CHUNK_SIZE      = 512        # 256 samples × 2 bytes (int16)
FS              = 16000      # Tần số lấy mẫu (Hz)
DISPLAY_SAMPLES = 40000      # Cửa sổ hiển thị: 2.5 giây (40,000 mẫu) khớp với ring buffer
FREQ_MAX_SHOW   = 4000       # Chỉ hiển thị dải tần giọng nói 0–4 kHz
VAD_THRESHOLD   = 1000       # Ngưỡng năng lượng VAD đồng bộ với main.c / audio_pipeline.c
CUTOFF_FREQ     = 150        # Tần số cắt của bộ lọc thông cao (Hz)

# ─── Tự động tìm cổng STM32 ──────────────────────────────────────────────────
def find_stm32_port():
    ports = list(serial.tools.list_ports.comports())
    stm32_ports = []

    print("Các cổng serial tìm thấy:")
    for p in ports:
        print(f"  - {p.device}: {p.description} (PID: {p.pid}, VID: {p.vid})")
        if p.vid == 0x0483 and p.pid == 0x5740:
            stm32_ports.append(p.device)

    if len(stm32_ports) == 1:
        print(f"Tự động chọn: {stm32_ports[0]}")
        return stm32_ports[0]
    elif len(stm32_ports) > 1:
        print("Tìm thấy nhiều cổng STM32:")
        for idx, port in enumerate(stm32_ports):
            print(f"  {idx + 1}. {port}")
        val = input("Chọn số tương ứng: ")
        try:
            return stm32_ports[int(val) - 1]
        except Exception:
            return stm32_ports[0]

    if len(ports) > 0:
        acm1 = [p.device for p in ports if "ttyACM1" in p.device]
        if acm1:
            print(f"Mặc định chọn: {acm1[0]}")
            return acm1[0]
        print("Không phát hiện STM32 tự động:")
        for idx, p in enumerate(ports):
            print(f"  {idx + 1}. {p.device} ({p.description})")
        val = input("Chọn số cổng: ")
        try:
            return ports[int(val) - 1].device
        except Exception:
            return ports[0].device
    else:
        print("Không tìm thấy cổng serial nào!")
        return None

PORT = find_stm32_port()
if not PORT:
    print("Vui lòng kết nối STM32 qua cổng USB OTG.")
    exit()

try:
    ser = serial.Serial(PORT, BAUD, timeout=1)
    ser.reset_input_buffer()
    print(f"Đã mở {PORT} thành công.")
except Exception as e:
    print(f"Lỗi: Không thể mở {PORT}. {e}")
    print(f"Mẹo: sudo chmod 666 {PORT}")
    exit()

# ─── Đệm chứa dữ liệu dạng sóng 2.5s ──────────────────────────────────────────
data_buffer = np.zeros(DISPLAY_SAMPLES, dtype=np.float32)

# Khởi tạo Welchs PSD để tính toán hình dáng tần số
norm_init = data_buffer / 32768.0
freqs_psd, psd_init = signal.welch(norm_init, fs=FS, nperseg=1024)
psd_max_idx = np.searchsorted(freqs_psd, FREQ_MAX_SHOW)
freqs_show = freqs_psd[:psd_max_idx]

# Biến đếm thời gian chờ VAD (VAD Hangover) đồng bộ với audio_pipeline.c
# 0.4 giây. Ở 16kHz, 0.4s = 6400 mẫu. Mỗi chunk đọc là 256 mẫu -> 25 chunks.
VAD_HANGOVER_CHUNKS = 25
vad_hangover_counter = 0

# ─── Cấu hình Giao diện Matplotlib (Premium Dark Theme) ────────────────────────
plt.style.use('dark_background')
fig = plt.figure(figsize=(12, 8))
fig.canvas.manager.set_window_title("Opensesame Audio Analyzer")
fig.patch.set_facecolor('#121214')

gs = gridspec.GridSpec(2, 1, figure=fig, hspace=0.4, height_ratios=[1, 1])

# ── Biểu đồ 1: Dạng sóng thời gian thực (Waveform - 2.5s) ──────────────────────
ax_wave = fig.add_subplot(gs[0])
ax_wave.set_facecolor('#18181b')
time_axis_s = np.arange(DISPLAY_SAMPLES) / FS
(line_wave,) = ax_wave.plot(time_axis_s, data_buffer, color='#00e5ff', lw=0.7, label="PCM Audio")
ax_wave.set_ylim(-12000, 12000)
ax_wave.set_xlim(0, DISPLAY_SAMPLES / FS)
ax_wave.axhline(0, color='#27272a', lw=0.8)
ax_wave.set_title("Dạng sóng thời gian thực (2.5 giây - Cửa sổ Edge Impulse)", color='#e4e4e7', fontsize=11, fontweight='bold')
ax_wave.set_ylabel("Biên độ (int16)", color='#a1a1aa')
ax_wave.set_xlabel("Thời gian (giây)", color='#a1a1aa')
ax_wave.tick_params(colors='#71717a')
for spine in ax_wave.spines.values():
    spine.set_edgecolor('#27272a')

# Nhãn VAD dạng Text Overlay
text_vad = ax_wave.text(
    0.02, 0.90, "",
    transform=ax_wave.transAxes,
    fontsize=12, fontweight='bold',
    bbox=dict(facecolor='#1e1e24', alpha=0.9, edgecolor='#27272a', boxstyle='round,pad=0.5')
)

# ── Biểu đồ 2: Phổ tần số (Frequency Spectrum - Logarithmic dB) ─────────────────
ax_spec = fig.add_subplot(gs[1])
ax_spec.set_facecolor('#18181b')
(line_psd,) = ax_spec.plot(freqs_show, np.full(len(freqs_show), -90), color='#ffb300', lw=1.2, label="Mức âm lượng (dBFS)")
ax_spec.set_xlim(0, FREQ_MAX_SHOW)
ax_spec.set_ylim(-90, 0)  # Thang logarit dBFS từ cực nhỏ đến mức bão hòa
ax_spec.set_ylabel("Cường độ âm lượng (dBFS)", color='#a1a1aa')
ax_spec.set_xlabel("Tần số (Hz)", color='#a1a1aa')
ax_spec.set_title("Phổ tần số thời gian thực (Thang Logarit dBFS)", color='#e4e4e7', fontsize=11, fontweight='bold')
ax_spec.tick_params(colors='#71717a')
ax_spec.grid(True, color='#27272a', linestyle=':', alpha=0.6)
for spine in ax_spec.spines.values():
    spine.set_edgecolor('#27272a')

# Vẽ đường thẳng chỉ ra tần số cắt 150 Hz của bộ lọc thông cao
line_cutoff = ax_spec.axvline(
    CUTOFF_FREQ, color='#ef4444', lw=1.5, linestyle='--',
    label=f"Tần số cắt {CUTOFF_FREQ}Hz (Bộ lọc thông cao)"
)
# Đổ bóng nhẹ vùng bị bộ lọc chặn (<150Hz) để người dùng dễ nhận biết
ax_spec.axvspan(0, CUTOFF_FREQ, color='#ef4444', alpha=0.08)
ax_spec.legend(loc='upper right', facecolor='#1e1e24', edgecolor='#27272a')

# ─── Animation Update Loop ───────────────────────────────────────────────────
def update(frame):
    global data_buffer, vad_hangover_counter

    # Đọc chunk 512 bytes (256 mẫu) từ serial gửi từ board
    raw = ser.read(CHUNK_SIZE)
    if len(raw) != CHUNK_SIZE:
        return line_wave, line_psd, text_vad

    # Chuyển đổi dữ liệu sang mảng số thực float32
    new_samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32)

    # Tính toán năng lượng VAD hiện tại của chunk (độ lệch tuyệt đối trung bình)
    energy = int(np.mean(np.abs(new_samples)))

    # Cuộn đệm dữ liệu 2.5s (đẩy mẫu cũ đi, thêm mẫu mới vào cuối)
    data_buffer = np.roll(data_buffer, -len(new_samples))
    data_buffer[-len(new_samples):] = new_samples

    # Cập nhật Dạng sóng
    line_wave.set_ydata(data_buffer)

    # Tính toán Phổ tần số dBFS trên 2048 mẫu gần nhất (~128ms) để phản ứng tức thời (real-time)
    recent_samples = data_buffer[-2048:] / 32768.0
    _, psd = signal.welch(recent_samples, fs=FS, nperseg=1024)
    # Đổi sang dBFS (logarit)
    psd_db = 10 * np.log10(psd[:psd_max_idx] + 1e-12)
    line_psd.set_ydata(psd_db)

    # Xử lý Logic VAD Hangover (Khoảng chờ 0.4s giống trên STM32)
    vad_active = False
    if energy > VAD_THRESHOLD:
        vad_hangover_counter = VAD_HANGOVER_CHUNKS
        vad_active = True
    else:
        if vad_hangover_counter > 0:
            vad_hangover_counter -= 1
            vad_active = True
        else:
            vad_active = False

    # Cập nhật nhãn trạng thái VAD
    if vad_active:
        text_vad.set_text(f"🎙 VAD: ACTIVE (Năng lượng: {energy} > {VAD_THRESHOLD})")
        text_vad.set_color('#10b981')  # Màu xanh lá sáng khi có tiếng người
        text_vad.get_bbox_patch().set_edgecolor('#10b981')
    else:
        text_vad.set_text(f"🤫 VAD: INACTIVE (Năng lượng: {energy} <= {VAD_THRESHOLD})")
        text_vad.set_color('#3b82f6')  # Màu xanh dương khi im lặng / nhiễu nhỏ
        text_vad.get_bbox_patch().set_edgecolor('#3b82f6')

    return line_wave, line_psd, text_vad

# Khởi tạo animation
ani = FuncAnimation(
    fig, update,
    interval=20,    # ~50 FPS để cập nhật siêu mượt
    blit=True,
    cache_frame_data=False
)

try:
    plt.show()
except KeyboardInterrupt:
    pass
finally:
    ser.close()
    print("Đã đóng cổng serial.")
