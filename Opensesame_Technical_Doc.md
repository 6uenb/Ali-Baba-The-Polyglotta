# Opensesame — Tài liệu kỹ thuật dự án

## Tổng quan

Dự án nhận dạng keyword tiếng nói đa ngôn ngữ chạy trên STM32F407VG Discovery. Khi người dùng nói đúng keyword, board gửi tín hiệu về PC qua USB CDC và điều khiển LED trạng thái.

**Keyword mục tiêu:** "Vừng ơi mở ra" (tiếng Việt), "Open Sesame" (tiếng Anh)

---

## Phần cứng

| Thành phần | Chi tiết |
|---|---|
| Board | STM32F407VG Discovery (STM32F407VGTx, LQFP100) |
| MCU | Cortex-M4F, 168MHz, 192KB RAM, 1MB Flash |
| Mic | MP45DT02 (PDM mic, có sẵn trên shield) |
| Kết nối PC | Micro USB (USB OTG FS — virtual COM port) |
| LED trạng thái | PD12 (xanh), PD14 (đỏ) — có sẵn trên board |
| Nút bấm | PA0 (Blue PushButton) — có sẵn trên board |

---

## Pipeline xử lý

```
MP45DT02 (PDM)
    ↓ I2S2 + DMA Circular
PDM → PCM conversion (libPDMFilter)
    ↓ 16kHz, 16-bit
High-pass filter (IIR biquad, cutoff 150Hz)
    ↓
VAD — Speech Activity Detection (energy threshold)
    ↓ chỉ pass khi có tiếng người
Inference buffer (sliding window 2.5s)
    ↓ 40,000 samples → Edge Impulse SDK
MFCC extraction + Neural network inference
    ↓ confidence score
Threshold check (≥85% trigger)
    ↓
State machine (LOCKED ↔ OPENED)
    ↓
LED + USB CDC output
```

---

## Cấu hình CubeMX (Project: Opensesame)

### System Clock

| Tham số | Giá trị |
|---|---|
| HSE | 8MHz (Crystal/Ceramic Resonator) |
| PLL Source | HSE |
| PLLM / PLLN / PLLP | /8 × 336 /2 |
| SYSCLK / HCLK | 168MHz |
| APB1 | 42MHz (/4) |
| APB2 | 84MHz (/2) |
| PLLI2SN / PLLI2SR | 256 / 5 → **51.2MHz** |
| I2S clock error | **0.0%** |

### I2S2 (Mic MP45DT02)

| Tham số | Giá trị |
|---|---|
| Mode | Half-Duplex Master (Receive Only) |
| Standard | I2S Philips |
| Data/Frame format | 16 Bits Data on 16 Bits Frame |
| Audio frequency | **64kHz** (real: 64.0 KHz, error 0.0%) |
| Clock polarity | Low |
| Clock source | I2S PLL Clock (51.2MHz) |
| **Lý do 64kHz** | MP45DT02 là PDM mic — sau decimation x128 ra 16kHz PCM |

**Pins I2S2:**

| Pin | Tín hiệu | Ghi chú |
|---|---|---|
| PB10 | I2S2_CK | Clock cho MP45DT02 (GPIO Speed: VERY_HIGH) |
| PC3 | I2S2_SD | PDM data từ MP45DT02 (GPIO Speed: VERY_HIGH) |
| PB12 | I2S2_WS | Tự assign bởi board preset, không dùng thực tế |

### DMA (SPI2_RX)

| Tham số | Giá trị |
|---|---|
| DMA Request | SPI2_RX |
| Stream | DMA1 Stream 3 |
| Direction | Peripheral To Memory |
| Mode | **Circular** |
| Priority | **Very High** |
| Data Width (Peripheral) | Half Word (16-bit) |
| Data Width (Memory) | Half Word (16-bit) |
| Memory Increment | Enable |
| Peripheral Increment | Disable |
| FIFO | **Disable** |

### PDM2PCM (Middleware)

| Tham số | Giá trị | Ghi chú |
|---|---|---|
| Bit order | **MSB** (PDM_FILTER_BIT_ORDER_MSB) | Bắt buộc đối với MP45DT02 |
| Endianness | **LE** (PDM_FILTER_ENDIANNESS_LE) | Chuẩn Little-Endian của ARM |
| Input Channels | **1** (Mono) | Micro đơn |
| Output Channels | **1** (Mono) | PCM mono |
| Decimation factor | **128** (PDM_FILTER_DEC_FACTOR_128) | Chuyển clock 2.048 MHz về 16 kHz PCM |
| Output samples number | **16** | Số mẫu giải mã mỗi lần gọi bộ lọc |
| Mic gain | **16** | Lượng khuếch đại (dB) tránh rè / quá nhỏ |

### USB OTG FS + CDC

| Tham số | Giá trị |
|---|---|
| Mode | Device_Only |
| Activate_VBUS | Enable |
| Activate_SOF | **Disable** |
| Class | Communication Device Class (Virtual Port Com) |
| VID / PID | 1155 / 22336 |

**Pins USB:**

| Pin | Tín hiệu |
|---|---|
| PA9 | VBUS_FS |
| PA10 | OTG_FS_ID |
| PA11 | OTG_FS_DM |
| PA12 | OTG_FS_DP |

### GPIO

| Pin | Label (Board Default) | Mode | Dùng cho |
|---|---|---|---|
| PD12 | LD4 [Green_Led] | Output | LED_OPEN (trạng thái mở) |
| PD13 | LD3 [Orange Led] | Output | Dự phòng |
| PD14 | LD5 [Red Led] | Output | LED_LOCK (trạng thái khoá) |
| PD15 | LD6 [Blue Led] | Output | Dự phòng |
| PA0 | B1 [Blue PushButton] | Input, NOPULL | Nút chuyển về LOCKED |

> **Lưu ý:** Label giữ nguyên mặc định của board — không đổi. Trong code dùng tên HAL mặc định.

```c
/* Ví dụ dùng LED trong code */
HAL_GPIO_WritePin(GPIOD, GPIO_PIN_12, GPIO_PIN_SET);   // LED_OPEN ON
HAL_GPIO_WritePin(GPIOD, GPIO_PIN_14, GPIO_PIN_RESET); // LED_LOCK OFF

/* Đọc button */
HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_0); // 1 = pressed
```

### NVIC

| Interrupt | Enabled | Preemption Priority | Sub Priority |
|---|---|---|---|
| DMA1 Stream3 global | ✅ | 5 | 0 |
| USB OTG FS global | ✅ | 6 | 0 |
| Priority Group | — | **4 bits preemption** | — |

> **Lý do không dùng priority 0:** Conflict với HAL SysTick. Audio DMA cần cao nhất trong user space → priority 5.

### SYS Timebase

| Tham số | Giá trị |
|---|---|
| Timebase Source | **TIM6** |
| Debug | Serial Wire |

> **Lý do dùng TIM6:** Edge Impulse SDK dùng SysTick để đo thời gian inference — tránh conflict bằng cách chuyển HAL timebase sang TIM6.

### Project Manager

| Tham số | Giá trị |
|---|---|
| Toolchain | **CMake** |
| Compiler | GCC |
| Minimum Heap Size | **0x800** (2KB) |
| Minimum Stack Size | **0x800** (2KB) |
| Generate .c/.h pairs | ✅ Enable |
| Keep user code | ✅ Enable |

> **Lý do Heap 0x800:** USB CDC dùng dynamic allocation nội bộ — heap nhỏ hơn gây crash lúc init.

### Peripherals không generate code (disabled)

| Peripheral | Lý do bỏ |
|---|---|
| I2C1 | CS43L22 audio DAC — không dùng |
| I2S3 | CS43L22 — không dùng |
| SPI1 | LIS302DL accelerometer — không dùng |
| USART2 | Thay bằng USB CDC |

---

## Buffer và Memory Layout

```
RAM 192KB phân bổ:
  ccm_buffer[30000] × 2 bytes = 60KB     → đặt tại CCMRAM (CPU-coupled, truy cập cực nhanh)
  sram_buffer[10000] × 2 bytes = 20KB    → đặt tại SRAM1 (chứa phần còn lại của đệm vòng)
  Edge Impulse model weights              ≈ 50-80KB  → Flash
  USB CDC stack + heap                    ≈ 8KB
  PDM buffer[2048] × 2 bytes             = 4KB
  PCM buffer[256] × 2 bytes              = 0.5KB
  Stack + các biến khác                  ≈ 10KB
```

> **Tối ưu hóa Phân bổ RAM (CCMRAM + SRAM1)**:
> Vì tổng kích thước bộ đệm vòng 2.5s là 40,000 mẫu (`80 KB`), trong khi vùng nhớ CCMRAM chỉ có tối đa `64 KB`, bộ đệm được chia thành hai phần ghép ảo:
> 1. `ccm_buffer[30000]` (`60 KB`) được đặt tại vùng nhớ tốc độ cao **CCMRAM** (vẫn chừa lại 4 KB trống phòng hờ cho CPU).
> 2. `sram_buffer[10000]` (`20 KB`) đặt tại **SRAM1**.
> 
> Việc này giảm tải dung lượng SRAM1 tiêu thụ từ 80 KB xuống chỉ còn **20 KB**, giải phóng 60 KB SRAM1 cho Stack, Heap, và USB CDC, đảm bảo an toàn tuyệt đối chống crash hệ thống.
> Người dùng (Edge Impulse) truy cập dữ liệu liền mạch thông qua hàm ánh xạ ảo `audio_ring_buffer_get_sample()`.

### Thông số audio buffer

| Tham số | Giá trị | Lý do |
|---|---|---|
| Sample rate | 16kHz | Chuẩn Edge Impulse KWS |
| Window size | 2.5s = 40,000 samples | Cover keyword dài nhất |
| Stride | 0.5s = 8,000 samples | Sliding window, balance latency/CPU |
| PDM chunk | 1024 samples | DMA half/full callback |
| PCM sau decimation | 128 samples/chunk | Decimation ratio 128 (gom 2 nửa = 256 mẫu) |

---

## Phần mềm và công cụ

### Development

| Công cụ | Version | Link |
|---|---|---|
| STM32CubeMX | 6.17.0 | [st.com](https://www.st.com/en/development-tools/stm32cubemx.html) |
| STM32Cube FW F4 | V1.28.3 | Qua CubeMX |
| VSCode | Latest | [code.visualstudio.com](https://code.visualstudio.com) |
| arm-none-eabi-gcc | Latest | ARM toolchain |
| CMake | ≥3.22 | [cmake.org](https://cmake.org) |
| OpenOCD | Latest | Flash/debug qua ST-Link |

**VSCode extensions cần thiết:**
- CMake Tools
- Cortex-Debug
- C/C++ Extension Pack

### Machine Learning

| Công cụ | Mục đích |
|---|---|
| Edge Impulse Studio | Train model KWS |
| Edge Impulse CLI | Export C++ SDK |
| Mozilla Common Voice | Dataset unknown/tiếng Việt |
| ESC-50 | Dataset noise |

---

## Edge Impulse Configuration

| Tham số | Giá trị |
|---|---|
| Window size | 2500ms |
| Window stride | 500ms |
| Sample rate | 16000Hz |
| DSP block | MFCC |
| Model | MFCC + small CNN hoặc MLP |
| Quantization | **Int8** (giảm 4× model size) |
| Target | Cortex-M4F |

### Classes

| Class | Số mẫu tối thiểu | Nội dung |
|---|---|---|
| `vung_oi_mo_ra_vn` | 80–120 | Keyword chính — thu qua mic board |
| `open_sesame_en` | 60–80 | Keyword tiếng Anh |
| `noise` | 50–80 | Tiếng ồn môi trường (quạt, điều hoà, xe) |
| `unknown` | 150–180 | Tiếng Việt random + tiếng Anh random + biến thể sai keyword |

**Phân bổ unknown (150–180 mẫu):**
- 40 mẫu: tiếng Việt thông thường (Mozilla Common Voice)
- 40 mẫu: tiếng Anh thông thường (Google Speech Commands)
- 30 mẫu: biến thể sai keyword (sai tone, thiếu âm tiết)
- 20 mẫu: silence/breath sounds
- 20 mẫu: ngôn ngữ khác nếu cần

---

## Thu data

### Nguyên tắc

> **Bắt buộc thu qua mic MP45DT02 trên board** — model học màu âm của mic cụ thể. Thu bằng mic khác → mismatch → accuracy giảm mạnh.

### Yêu cầu mẫu keyword

| Yêu cầu | Chi tiết |
|---|---|
| Độ dài mẫu | 3.0–3.5s (keyword 2.5s + padding 200–400ms mỗi đầu) |
| Số người thu | Tối thiểu 3 người (giọng khác nhau) |
| Môi trường | Phòng yên tĩnh + phòng có quạt/điều hoà |
| Khoảng cách mic | 30cm, 50cm, 1m |
| Tốc độ đọc | Nhanh, bình thường, chậm |

### Augmentation trong Edge Impulse

Bật augmentation để từ 50 mẫu clean → 150–200 mẫu hiệu quả:
- Add background noise
- Time stretch ±10%
- Pitch shift nhẹ
- Add reverb

---

## State Machine

*   **Trạng thái LOCKED (Cửa đóng):**
    *   LED Đỏ (PD14) = OFF, LED Xanh lá (PD12) = OFF (ở trạng thái chờ).
    *   Liên tục lắng nghe và chạy inference khi VAD phát hiện có tiếng nói.
*   **Trạng thái UNLOCKED (Cửa mở):**
    *   LED Xanh lá (PD12) = ON (Cửa mở), LED Đỏ (PD14) = OFF.
    *   **Cơ chế khóa:** Không tự động khóa lại (no auto-timeout), chỉ khóa lại khi nhấn nút bấm **User Button (PA0)** trên board hoặc nhận lệnh khóa.
    *   **Chốt chặn an toàn (Inference Guard):** Khi ở trạng thái UNLOCKED, mọi yêu cầu chạy inference mới từ ngắt DMA đều bị bỏ qua ngay lập tức để tránh tranh chấp trạng thái (Race Condition).
*   **Trạng thái PENALTY (Phạt khóa do nhập sai):**
    *   LED Đỏ (PD14) = ON (Báo hiệu khóa hệ thống trong 3 giây), LED Xanh lá (PD12) = OFF.
    *   Tự động giải trừ phạt và quay về `LOCKED` sau 3 giây.
    *   Mọi inference đều bị bỏ qua trong thời gian phạt.

---

## Giao thức Truyền dữ liệu Xác thực (Authenticated CDC Protocol)

Để đáp ứng yêu cầu truyền lệnh được xác thực chống giả mạo (Task 1 & 2), MCU thực hiện ký mã hóa tất cả các gói tin trạng thái bằng bộ tính toán **Hardware CRC32** tích hợp trên STM32F407 kết hợp với mã khóa bí mật (Pre-shared Key).

### 1. Cấu hình bảo mật (Shared Key)
*   **Key bí mật:** `QUNG` (Mã Hex ASCII: **`0x51554E47`**).
*   **Thuật toán CRC:** CRC32 chuẩn Ethernet (Polynomial: `0x04C11DB7`, Giá trị khởi tạo: `0xFFFFFFFF`, không đảo ngược dữ liệu vào/ra).

### 2. Định dạng các gói tin gửi về PC
MCU gửi dữ liệu dạng dòng text kết thúc bằng dấu xuống dòng `\n`, các trường phân tách bằng dấu hai chấm `:`:

*   **Báo hiệu khởi động (Boot):**
    `SYSTEM_BOOT:<counter>:<signature>\n`
    *   *Ví dụ:* `SYSTEM_BOOT:0:0x51C2A34F\n` (Counter khởi đầu luôn bằng 0).
*   **Mở khóa thành công (Unlock):**
    `DOOR_UNLOCKED:<counter>:<signature>:<confidence>\n`
    *   *Ví dụ:* `DOOR_UNLOCKED:1:0x6010FE6C:0.95\n`
*   **Đóng khóa cửa (Lock):**
    `DOOR_LOCKED:<counter>:<signature>\n`
    *   *Ví dụ:* `DOOR_LOCKED:2:0x1F2A3B4C\n`
*   **Từ chối truy cập & Chẩn đoán (Rejection & Diagnostics - Task 3 & 4):**
    `DOOR_REJECTED:<counter>:<signature>:<reason>:<confidence>:<zcr>:<ste>\n`
    *   *Ví dụ:* `DOOR_REJECTED:3:0x5BC71F80:mispronunciation:0.56:18794:1162\n`

#### Giải nghĩa các trường dữ liệu:
1.  **`<counter>`**: Bộ đếm tuần tự tăng dần (uint32_t) để chống tấn công phát lại (Replay Attack). PC chỉ chấp nhận gói tin có `counter > last_counter` (trừ khi reset bằng `SYSTEM_BOOT`).
2.  **`<signature>`**: Chữ ký 32-bit (dạng hex `0xXXXXXXXX`) tính bằng: `HAL_CRC_Calculate(&hcrc, [Command_ID, Counter, SHARED_KEY], 3)`.
    *   *Command ID tương ứng:* `SYSTEM_BOOT = 0`, `DOOR_UNLOCKED = 1`, `DOOR_LOCKED = 2`, `DOOR_REJECTED = 3`.
3.  **`<reason>`**: Lý do chẩn đoán từ chối:
    *   `mispronunciation`: Đọc gần đúng (Keyword Score từ 0.50 đến 0.84).
    *   `incorrect_passphrase`: Sai từ khóa (Keyword Score < 0.50, có giọng nói, lớp `unknown` chiếm ưu thế).
    *   `noise`: Nhiễu môi trường hoặc im lặng (lớp `noise` chiếm ưu thế hoặc năng lượng STE cực thấp).
4.  **`<zcr>`**: Zero Crossing Rate (Tỷ lệ đổi dấu tín hiệu) tính trên 40,000 mẫu âm thanh PCM 2.5s.
5.  **`<ste>`**: Short-Time Energy (Năng lượng trung bình biên độ tuyệt đối) tính trên 40,000 mẫu PCM.

---

## Giải thuật Xác thực và FFT trên PC (Dành cho Web App / Backend)

Khi xây dựng Web App ở luồng phát triển khác, Backend cần triển khai các giải thuật sau để xác thực và phân tích phổ tần:

### 1. Thuật toán tái tạo CRC32 của STM32F4 (Python)
Hàm tính toán CRC32 tương thích 100% với Hardware CRC của board STM32F407:
```python
def stm32_crc32(data_words):
    """Tính CRC32 khớp 100% với khối phần cứng của STM32F407."""
    crc = 0xFFFFFFFF
    for word in data_words:
        crc ^= word
        for _ in range(32):
            if crc & 0x80000000:
                crc = ((crc << 1) ^ 0x04C11DB7) & 0xFFFFFFFF
            else:
                crc = (crc << 1) & 0xFFFFFFFF
    return crc

# Ví dụ Verify Signature cho DOOR_UNLOCKED (CMD_ID = 1), Counter = 9
# Expected Signature = stm32_crc32([1, 9, 0x51554E47])
```

### 2. Thuật toán phân tích phổ tần (FFT / Spectrogram) từ file WAV
Bộ phân tích ở Backend (`analyzer.py`) xử lý file WAV thô bằng cách chuẩn hóa dữ liệu 16-bit PCM thành float `[-1.0, 1.0]`, sau đó tính toán phổ FFT, Spectrogram và Energy Envelope:

*   **Phổ FFT tuyến tính (FFT Spectrum)**: Tính biên độ FFT trên dải tần từ $0 - 5\text{ kHz}$ và chuyển sang thang đo logarit decibel (dB) với dải động 80 dB.
*   **Ảnh phổ Spectrogram Logarit (Log-F Spectrogram)**:
    *   Tính toán phổ spectrogram tuyến tính (512 mẫu FFT, 256 mẫu hop).
    *   Nội suy tuyến tính (Linear Interpolation) 40 điểm tần số logarit từ $f_{\text{min}} = 80\text{ Hz}$ đến $f_{\text{max}} = 5000\text{ Hz}$ để giãn nở tần số thấp của giọng nói và nén tần số sibilant cao.
    *   Chuyển sang dB và chuẩn hóa về dải động 55 dB để vẽ trực quan.
*   **Đường bao năng lượng RMS thô (Raw Energy Envelope)**:
    *   Tính RMS của từng khung tín hiệu PCM 16-bit mà không chuẩn hóa phần trăm để giữ nguyên giá trị biên độ thực tế phục vụ hiệu chuẩn VAD.

```python
# Ví dụ tính toán Log-spaced Spectrogram trong Backend
def compute_log_f_spectrogram(linear_spec, fs=16000, n_fft=512, f_min=80.0, f_max=5000.0, rows=40):
    log_freqs = f_min * (f_max / f_min) ** (np.arange(rows) / (rows - 1))
    bin_indices = log_freqs * n_fft / fs
    log_spec = []
    for frame in linear_spec:
        row_vals = []
        for idx in bin_indices:
            idx_low = int(np.floor(idx))
            idx_high = min(int(np.ceil(idx)), len(frame) - 1)
            alpha = idx - idx_low
            val = (1.0 - alpha) * frame[idx_low] + alpha * frame[idx_high]
            row_vals.append(val)
        log_spec.append(row_vals)
    return np.array(log_spec)
```

---

## Lưu ý quan trọng khi code

### 1. USB CDC và inference không xung đột nếu dùng đúng

```c
// ✅ Đúng — gửi CDC sau khi inference xong, có timeout
uint32_t t = HAL_GetTick();
while (CDC_Transmit_FS(buf, len) == USBD_BUSY) {
    if (HAL_GetTick() - t > 10) break;
}

// ❌ Sai — không gọi CDC trong interrupt context
void HAL_I2S_RxHalfCpltCallback(void) {
    CDC_Transmit_FS(...); // KHÔNG làm thế này
}
```

### 2. VAD và High-pass Filter đã được tích lũy vào audio_pipeline

* **High-pass Filter**: Thiết lập tần số cắt $F_c = 150\text{ Hz}$ để lọc bỏ nhiễu rung cơ học và tiếng ù nền ở đáy.
  * Các hệ số Butterworth bậc 2:
    * `IIR_B0 = 0.95920315f`, `IIR_B1 = -1.91840630f`, `IIR_B2 = 0.95920315f`
    * `IIR_A1 = 1.91674122f`, `IIR_A2 = -0.92007138f`
* **VAD (Voice Activity Detection)**: Tính năng lượng trung bình biên độ tuyệt đối trên mỗi khối 128 mẫu và kiểm tra theo ngưỡng thực nghiệm:
  * `VAD_THRESHOLD = 1000` (được tune dựa trên thực tế nhiễu nền phòng ~800 và tiếng nói ~1000-10000).
  * `VAD_HANGOVER_BLOCKS = 50` (khoảng 400ms trễ để giữ LED Cam PD13 sáng ổn định giữa các âm tiết).

### 3. Thứ tự init trong main.c

```c
MX_GPIO_Init();
MX_DMA_Init();       // DMA phải init TRƯỚC I2S
MX_I2S2_Init();
MX_USB_DEVICE_Init();
MX_TIM6_Init();      // Timebase
// Sau đó mới bắt đầu DMA receive
HAL_I2S_Receive_DMA(&hi2s2, pdm_buffer, PDM_BUFFER_SIZE);
```

### 4. Khi tích hợp Edge Impulse SDK

Không tự tính MFCC — dùng hoàn toàn của SDK:

```c
signal_t signal;
numpy::signal_from_buffer(inference_buffer, 40000, &signal);

ei_impulse_result_t result;
EI_IMPULSE_ERROR err = run_classifier(&signal, &result, false);

float confidence = result.classification[KEYWORD_IDX].value;
```

### 5. Khắc phục lỗi Microphone Sleep/Flatline & CubeMX Overwrite

> [!WARNING]
> **Lưu ý cực kỳ quan trọng về 2 lỗi nghiêm trọng khi cấu hình:**
>
> 1. **Lỗi Flatline (Microphone Sleep/Không có dữ liệu)**:
>    * Ban đầu I2S2 Audio Frequency được đặt là `32kHz`, sinh ra PDM clock khoảng $1.02\text{ MHz}$ (sát giới hạn dưới $1.0\text{ MHz}$ của MP45DT02). Khi kết hợp với tốc độ GPIO `LOW` mặc định, sườn xung nhịp bị bo tròn khiến micro không hoạt động và chỉ trả về dữ liệu phẳng lỳ (`0x0000` hoặc `0xFFFF`).
>    * **Khắc phục**: Đặt I2S2 Audio Frequency thành **`64000` Hz** (64kHz) để tạo clock ổn định **`2.048 MHz`**, đồng thời đổi tốc độ chân GPIO `PC3` và `PB10` thành **`VERY_HIGH`** trong CubeMX.
>
> 2. **Lỗi bị ghi đè/xóa code khi Generate Code từ file .ioc**:
>    * Vòng lặp chính trong `main.c` cần gọi `audio_pipeline_process();` liên tục. Nếu viết hàm này ở ngoài các thẻ ghi chú `USER CODE` của CubeMX, hàm sẽ bị xóa sạch mỗi lần cấu hình lại file `.ioc` và sinh lại code.
>    * **Khắc phục**: Luôn đặt lệnh gọi hàm `audio_pipeline_process();` và các code khởi tạo tùy biến bên trong khối **`/* USER CODE BEGIN 3 */`** và **`/* USER CODE END 3 */`** trong `main.c`.

---

## Cấu trúc thư mục sau generate

```
Opensesame/
  Core/
    Src/
      main.c              ← vòng lặp chính, viết code tại đây
      audio_pipeline.c    ← tự tạo: PDM2PCM, VAD, buffer
      door_control.c      ← tự tạo: state machine, LED, button
      stm32f4xx_it.c      ← interrupt handlers (DMA callback)
    Inc/
      main.h
      audio_pipeline.h
      door_control.h
  Drivers/
    BSP/
      PDM2PCM/            ← thêm thủ công sau generate
        libPDMFilter_CM4_GCC_wc32.a
        PDMFilter.h
  edge-impulse-sdk/       ← thêm sau khi export từ Edge Impulse
  CMakeLists.txt          ← cần chỉnh để add PDM2PCM + EI SDK
  Opensesame.ioc
```

---

## Bước thực hiện theo thứ tự

```
Bước 1: Verify mic hoạt động
  → Stream PCM qua USB CDC về PC
  → Plot waveform, confirm 16kHz, không có noise lạ

Bước 2: Add PDM2PCM library
  → Copy libPDMFilter_CM4_GCC_wc32.a vào project
  → Chỉnh CMakeLists.txt

Bước 3: Implement audio pipeline
  → DMA callback → PDM2PCM → High-pass filter → VAD → buffer

Bước 4: Thu data và train model
  → Thu qua mic board, import Edge Impulse
  → Train, export C++ SDK

Bước 5: Tích hợp Edge Impulse SDK
  → Add SDK vào CMakeLists.txt
  → Kết nối buffer với run_classifier()

Bước 6: State machine và output
  → LED, button, USB CDC
  → Test đầu cuối
```

---

## File tham khảo

| File | Nội dung |
|---|---|
| `Opensesame.ioc` | CubeMX config đầy đủ |
| `AlibabaProject.ioc` | Project cũ — chỉ dùng để tham khảo, KHÔNG dùng lại |
| `CMakeLists.txt` | Cần chỉnh thủ công sau generate |

> `AlibabaProject.ioc` có lỗi: I2S clock sai (96MHz thay vì 51.2MHz), dùng FreeRTOS over-engineered, audio frequency error -0.26%. **Không dùng lại.**

---

## Các cải tiến kỹ thuật quan trọng (Step 5 — Tích hợp & Chẩn đoán)

Trong quá trình tích hợp mô hình nhận diện giọng nói và vận hành thử nghiệm trên phần cứng STM32F407, các cải tiến kỹ thuật sau đã được triển khai để giải quyết triệt để lỗi mất dữ liệu và xung đột cổng:

### 1. Di chuyển xử lý âm thanh vào ngắt DMA (Interrupt-driven DSP Pipeline)
*   **Vấn đề:** Quá trình tính toán trích xuất MFCC và chạy mô hình mạng nơ-ron mất khoảng 130ms trên luồng chính (`main loop`). Trong khoảng thời gian này, ngắt DMA microphone xảy ra liên tiếp mỗi 16ms nhưng không được giải mã kịp thời ở luồng chính, gây mất khoảng 8 khối dữ liệu âm thanh liên tiếp (~128ms). Dữ liệu trong Ring Buffer bị "thủng" lỗ chỗ, khiến mô hình chỉ nhận diện ra nhiễu (`noise`/`unknown`) và liên tục phạt đèn đỏ.
*   **Cải tiến:** Di chuyển toàn bộ pipeline xử lý bao gồm: giải mã PDM sang PCM (`MX_PDM2PCM_ProcessHalf`), lọc thông cao IIR 150Hz, chạy thuật toán VAD, và đẩy dữ liệu vào Ring Buffer vào **trực tiếp trong các hàm ngắt của DMA** (`audio_pdm_half_callback` và `audio_pdm_full_callback`).
*   **Hiệu quả:** Xử lý ngắt chỉ mất ~0.3ms. Khi ngắt xảy ra, nó sẽ tạm dừng (preempt) quá trình tính toán mô hình để nạp dữ liệu âm thanh mới liên tục vào Ring Buffer. Đảm bảo **tỷ lệ mất gói âm thanh là 0% (0% packet drop)**.

### 2. Bộ máy trạng thái (State Machine) & Cơ chế phạt chống Spam (Lockout Penalty)
Hệ thống sử dụng 4 đèn LED và 1 nút bấm để vận hành thiết bị như ổ khóa thông minh:
*   **LED Xanh lá (PD12 / LD4 - OPEN):** Biểu thị trạng thái cửa. Sáng = Cửa mở, Tắt = Cửa đóng.
*   **LED Cam (PD13 / LD3 - VAD):** Sáng khi VAD phát hiện có giọng nói lớn hơn ngưỡng năng lượng thực nghiệm.
*   **LED Xanh dương (PD15 / LD6 - DMA):** Nhấp nháy theo chu kỳ ngắt DMA để báo hiệu hệ thống mic hoạt động bình thường.
*   **LED Đỏ (PD14 / LD5 - LOCKOUT):** Biểu thị trạng thái phạt chống spam dò khóa.
*   **Cơ chế hoạt động:**
    1.  *Khởi động:* Cửa đóng (LED Xanh lá tắt). Hệ thống lắng nghe âm thanh.
    2.  *Nhận diện đúng (>= 85%):* Cửa mở (LED Xanh lá bật sáng), dừng nhận diện và giữ trạng thái mở vô thời hạn. Gửi gói dump âm thanh thành công về PC qua USB.
    3.  *Nút User Button (PA0):* Khi nhấn nút xanh lam này trên kit, cửa sẽ được khóa lại (LED Xanh lá tắt).
    4.  *Phạt sai liên tiếp (Penalty Lockout):* Mỗi lần nhận diện sai hoặc nghi ngờ (< 85%), bộ đếm lỗi tăng 1. Nếu tích lũy đủ **5 lần lỗi liên tục**, hệ thống chuyển sang trạng thái phạt: **LED Đỏ sáng liên tục trong 3 giây** và khóa hoàn toàn nhận diện. Hết 3 giây, LED Đỏ tắt và reset bộ đếm lỗi về 0.

### 3. Giao thức truyền dữ liệu âm thanh WAV tự động & Quét cổng Serial thông minh
*   **Giao thức đóng khung dữ liệu nhị phân (Binary Framing Protocol):** Khi nhận diện đạt độ tự tin >= 50%, vi điều khiển sẽ gửi Header `START_AUDIO_DUMP:<scores>:<samples_count>\n`, tiếp theo là 80,000 bytes dữ liệu PCM 16-bit thô chia thành các gói nhỏ 512 bytes gửi không chặn (non-blocking) qua USB, kết thúc bằng `\nEND_AUDIO_DUMP\n`.
*   **Nhận dạng USB tự động phía PC:** Cập nhật script `monitor_inference.py` sử dụng thư viện `pyserial` để quét cổng phần cứng. Script tự động quét và kết nối chính xác vào cổng **STM32 Virtual ComPort** (`/dev/ttyACM1` có VID: 1155, PID: 22336), thay vì bị nhầm lẫn kết nối vào cổng mạch nạp ST-Link (`/dev/ttyACM0`).
*   **Trích xuất WAV tự động:** Khi nhận được tín hiệu dump nhị phân, script Python tự động lưu thành file âm thanh dạng `.wav` chuẩn mono 16kHz 16-bit vào thư mục `inferences/confident/` (nếu >=85%) hoặc `inferences/uncertain/` (nếu từ 50% - 84%) để phục vụ phân tích chất lượng âm thanh ngoại tuyến. Dưới 50% điểm số sẽ không dump để tiết kiệm băng thông USB.

---

## Kế hoạch Thiết kế Web App Dashboard (Smart Lock Monitoring & Controls)

Dưới đây là đặc tả kiến trúc và thiết kế giao diện Web App hoàn chỉnh giúp theo dõi và điều khiển toàn bộ 4 task của dự án:

### 1. Công nghệ sử dụng (Tech Stack)
*   **Core Logic:** HTML5 (cấu trúc ngữ nghĩa) và Javascript (Vanilla JS cho giao tiếp WebSocket và vẽ đồ thị phổ tần).
*   **Styling (CSS):** CSS3 Vanilla với ngôn ngữ thiết kế **Premium Glassmorphism** (giao diện kính mờ), phối hợp biến CSS để tạo hệ màu HSL mượt mà.
*   **Backend Server:** FastAPI (Python) tích hợp thư viện `pyserial` để trực tiếp đọc/xác thực cổng USB CDC từ STM32, đồng thời chạy WebSocket server để đẩy dữ liệu thời gian thực lên giao diện.

### 2. Thiết kế Giao diện (Premium Glassmorphic Dark UI)
*   **Màu chủ đạo (Color Palette):**
    *   *Nền tối chủ đạo:* Deep Charcoal/Midnight Blue (`hsl(222, 47%, 11%)` đến `hsl(223, 47%, 7%)`).
    *   *Kính mờ:* Trắng mờ (`rgba(255, 255, 255, 0.05)`) kết hợp viền mờ (`border: 1px solid rgba(255, 255, 255, 0.1)`) và đổ bóng đổ bóng nhẹ.
    *   *Accent Success (Cửa mở/Valid):* Emerald Green (`hsl(142, 70%, 45%)`).
    *   *Accent Danger (Reject/Spam):* Crimson Red (`hsl(346, 84%, 49%)`).
    *   *Accent Warning (Đọc gần đúng):* Amber Gold (`hsl(38, 92%, 50%)`).
    *   *Accent Info (Speech/VAD):* Cyan Blue (`hsl(199, 89%, 48%)`).
*   **Typography:** Sử dụng Google Font **`Outfit`** hoặc **`Inter`** tạo cảm giác hiện đại, thanh thoát, thay thế cho font mặc định của trình duyệt.

### 3. Cấu trúc Giao diện (Layout & Components)
Giao diện hiển thị theo dạng Responsive Grid chia làm các khối Panel chuyên biệt:

#### Component A: Header & Connection Status
*   Tiêu đề chính: **"Ali Baba & The Polyglotta Dashboard"**
*   Badge trạng thái kết nối cổng Serial/WebSocket:
    *   `Connected`: Đèn LED xanh dương nhấp nháy mượt mà (chỉ báo nhịp thở - pulsing micro-animation).
    *   `Disconnected`: Đèn LED đỏ kèm text báo mất kết nối.

#### Component B: Virtual Actuator (Cave of Wonders - Task 2)
*   Nằm trung tâm giao diện là bộ kích hoạt giả lập **Cave of Wonders** dựa trên hình tượng đầu sư tử đá thần thoại trong phim Aladdin:
    *   **Nền giao diện:** Nền cát đêm sa mạc hoạt hình mềm mại với hiệu ứng làm mờ nhòe (`desert_night_bg.png`).
    *   **Đầu sư tử đá:** Vẽ bằng đồ họa vector inline `<svg>` sắc nét có kích thước vuông lớn `320px x 320px` để không bị méo lệch hình.
    *   **Hàm răng và Miệng sư tử:** Khi mở khóa (Unlock), hàm trên và hàm dưới trượt mở (ẩn nhóm răng đóng `#mc` và hiện nhóm răng mở `#mo`). Miệng sư tử tạo hình cười rộng (`80px x 75px`), bên trong lòng miệng hiển thị tấm ảnh đặc sản ẩm thực tương ứng của ngôn ngữ kích hoạt (Bò kho cho tiếng Việt, Fish and chips cho tiếng Anh, và Đĩa xúc xích cho tiếng Đức) kèm theo quầng lửa màu cam đỏ rực sáng bùng lên rồi dịu dần. Tấm ảnh và quầng lửa được đặt hoàn toàn phía dưới các lớp răng nanh vector để tạo cảm giác chiều sâu 3D chân thực.
    *   **Đèn trạng thái mắt sư tử (CSS Keyframe Animations):**
        *   *Trạng thái LOCKED (Mặc định):* Mắt sư tử phát sáng xanh lam lạnh (`#3730a3` với nhân sáng trắng `#c7d2fe`, độ mờ `0.45`).
        *   *Trạng thái UNLOCKED (Mở khóa):* Mắt sư tử chuyển màu xanh lục Emerald (`#10b981` với nhân sáng `#a7f3d0`), nhấp nháy theo hiệu ứng thở nhẹ nhàng (`eye-glow-breathe`).
        *   *Trạng thái PENALTY (Phạt do spam sai):* Toàn bộ đầu sư tử rung lắc dữ dội (`shake`), mắt sư tử đổi màu đỏ Crimson (`#f43f5e` với nhân sáng `#fecdd3`) và chớp nháy rất nhanh liên tục (`eye-glow-flash`).

#### Component C: Diagnostic Control & Confidence Level (Task 4)
*   Thanh tiến trình (Progress Bar) động chạy từ 0-100% hiển thị độ tin cậy (`confidence`) của kết quả nhận diện.
*   Bảng thông báo lý do chẩn đoán:
    *   `MISPRONUNCIATION`: Hiển thị màu vàng Amber, báo cho người dùng biết họ đã phát âm gần đúng từ khóa nhưng cần rõ chữ hơn.
    *   `INCORRECT_PASSPHRASE`: Hiển thị màu đỏ Crimson, báo họ nói sai từ khóa hoàn toàn.
    *   `NOISE / SILENCE`: Báo nhiễu lớn hoặc không nhận diện được giọng nói.

#### Component D: Phân tích Phổ tần số & Waveform (Task 3)
Hệ thống sử dụng ba thẻ **HTML5 `<canvas>`** để trực quan hóa tín hiệu nâng cao:
1.  **Dải sóng âm (Time Domain Waveform)**: 
    *   Trục hoành hiển thị thang thời gian tuyến tính thực tế từ **`0.0s` đến `2.5s`** (với vạch chia lưới mỗi `0.5s`).
    *   Trục tung hiển thị biên độ sóng âm được chuẩn hóa trong khoảng **`[-1.0, 1.0]`**.
2.  **Giản đồ phổ tần (FFT Frequency Spectrum)**:
    *   Trục hoành (Tần số) hiển thị dạng **tuyến tính (linear)** từ **`0 Hz` đến `5 kHz`** giúp quan sát khoảng cách các họa âm (harmonics) đều nhau.
    *   Trục tung (Biên độ) hiển thị thang **decibel logarit (dB)** từ **`-80 dB` đến `0 dB`**.
3.  **Ảnh phổ Spectrogram 2D & Cao độ (2D Spectrogram & Overlays)**:
    *   Trục tung (Tần số) sử dụng **thang đo logarit (Logarithmic Frequency Scale)** từ **`80 Hz` đến `5 kHz`** để hiển thị rõ nét chi tiết các formant nguyên âm ở tần số thấp, với các vạch chia lưới logarit tại **`250 Hz`**, **`500 Hz`**, **`1 kHz`**, **`2 kHz`**, và **`4 kHz`**.
    *   **Pitch Overlay ($F_0$)**: Vẽ đường cao độ màu xanh lá cây chồng lên spectrogram, sử dụng cùng thang đo logarit để trùng khớp hoàn toàn với vị trí formant giọng nói.
    *   **Energy Envelope Overlay**: Đường nét đứt màu xanh dương hiển thị năng lượng RMS thô của giọng nói trên thang đo cố định từ **`0` đến `5000`** ở lề phải, giúp người dùng xác minh trực quan khi nào năng lượng vượt ngưỡng VAD **`1000`** của vi điều khiển.

#### Component E: Event Log History (Nhật ký Sự kiện)
*   Danh sách cuộn hiển thị lịch sử các lần đóng/mở/từ chối cửa kèm dấu mốc thời gian (Timestamp) và trạng thái Validate chữ ký bảo mật.

#### Component F: So khớp mẫu phát âm (Template Matching / DTW)
*   Hiển thị điểm số tương đồng phát âm (%) so với mẫu từ khóa của các ngôn ngữ (tiếng Việt "Vừng ơi mở ra", tiếng Anh "Open Sesame", tiếng Đức "Sesam öffne dich").
*   Hiển thị phân tích mức độ khớp của từng âm tiết theo thang điểm màu (Xanh lá >= 80%, Vàng 65%-79%, Đỏ < 65%) để chẩn đoán phát âm sai.

### 4. Giao thức trao đổi dữ liệu (WebSockets JSON)
Backend FastAPI sẽ lắng nghe Serial, kiểm định CRC32. Sau khi xác thực đúng chữ ký, nó sẽ đóng gói JSON đẩy lên Client qua WebSocket:

*   **JSON Unlock:**
    `{"event": "unlock", "confidence": 0.95, "counter": 12, "signature": "0x..."}`
*   **JSON Lock:**
    `{"event": "lock", "counter": 13, "signature": "0x..."}`
*   **JSON Reject:**
    `{"event": "reject", "reason": "mispronunciation", "confidence": 0.62, "zcr": 18234, "ste": 1240, "counter": 14, "signature": "0x..."}`
*   **JSON Audio Spectrum (Task 3):**
    `{"event": "spectrum", "data": [0.12, 0.25, 0.45, ..., 0.02]}` (Mảng 100 điểm phổ tần để vẽ đồ thị).
*   **JSON Security Alert:**
    `{"event": "security_alert", "type": "replay_attack" / "invalid_signature", "message": "..."}`

