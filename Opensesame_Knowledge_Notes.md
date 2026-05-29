# Opensesame — Tài liệu đúc kết kiến thức phát triển (Developer Knowledge Notes)

Tài liệu này ghi lại những bài học kinh nghiệm và kiến thức kỹ thuật quan trọng rút ra trong quá trình phát triển hệ thống KWS (Keyword Spotting) trên STM32F407, đặc biệt là các vấn đề liên quan đến giao tiếp USB CDC, bộ dịch (compiler) và tối ưu hóa hệ thống nhúng.

---

## 1. Lỗi định dạng Float (`%f`) trong `printf`/`vsnprintf` trên MCU

### Triệu chứng
Khi MCU gửi chuỗi log có định dạng số thực (`%.4f` hoặc `%f`) như:
```cpp
ei_printf("START_AUDIO_DUMP:%.4f:%.4f:%.4f...\n", score_vn, score_en, ...);
```
Dữ liệu gửi về PC bị khuyết thiếu, rỗng hoặc bị treo, khiến Python script không thể parse được và nhận diện nhầm là dòng log text thông thường.

### Nguyên nhân
Bộ thư viện tiêu chuẩn rút gọn của ARM GCC dành cho vi điều khiển (`newlib-nano`) mặc định loại bỏ tính năng định dạng số thực (`%f`) để tiết kiệm dung lượng bộ nhớ Flash (giảm khoảng 15KB-20KB Flash). Linker flag `-Wl,-u,_printf_float` đôi khi không hoạt động hoặc không được kế thừa đúng cách giữa các target trong CMake.

### Giải pháp kỹ thuật tốt nhất (Compiler-Independent)
Thay vì phụ thuộc vào cấu hình bộ dịch, ta triển khai một hàm tự định dạng số thực thành chuỗi sử dụng các phép toán số nguyên cơ bản (nhân lên để lấy phần nguyên và phần thập phân):

```cpp
static void format_double_to_str(char *buf, float val) {
    if (val < 0) {
        *buf++ = '-';
        val = -val;
    }
    int32_t whole = (int32_t)val;
    // Lấy 4 chữ số thập phân, có làm tròn (+ 0.5f)
    int32_t frac = (int32_t)((val - (float)whole) * 10000.0f + 0.5f);
    if (frac >= 10000) {
        whole++;
        frac -= 10000;
    }
    sprintf(buf, "%ld.%04ld", (long)whole, (long)frac);
}
```
Sau đó in số thực dưới dạng chuỗi `%s` thông thường. Giải pháp này an toàn 100% trên mọi nền tảng MCU, chạy nhanh hơn và tiết kiệm Flash rất nhiều so với thư viện gốc.

---

## 2. Đồng bộ hóa truyền dữ liệu USB CDC (Tránh Race Condition)

### Triệu chứng
Dữ liệu nhị phân WAV hoặc các chuỗi log gửi qua cổng ảo USB CDC bị mất ký tự, lẫn rác hoặc bị đè chồng lấn lên nhau (đặc biệt khi gửi các khối lớn 512 bytes liên tục).

### Nguyên nhân
Hàm truyền dữ liệu của ST USB Device Library (`CDC_Transmit_FS`) là hàm **không chặn** (asynchronous). Khi gọi hàm này, nó chỉ setup con trỏ bộ đệm cho USB DMA rồi trả về `USBD_OK` ngay lập tức trong khi việc truyền tải phần cứng vẫn đang diễn ra. 
Nếu MCU ghi đè dữ liệu mới vào mảng bộ đệm tĩnh (`static` buffer) ngay sau khi hàm trả về, phần cứng USB DMA sẽ truyền đi dữ liệu mới đã bị thay đổi, gây méo mó dữ liệu trên PC.

### Giải pháp kỹ thuật
Trước khi thay đổi nội dung bộ đệm tĩnh hoặc gửi gói dữ liệu tiếp theo, bắt buộc phải kiểm tra trạng thái của thanh ghi truyền USB để chắc chắn gói cũ đã được gửi xong hoàn toàn:

```cpp
// Đợi USB CDC rảnh trước khi ghi đè / truyền
uint32_t start_t = HAL_GetTick();
while (1) {
    extern USBD_HandleTypeDef hUsbDeviceFS;
    USBD_CDC_HandleTypeDef *hcdc = (USBD_CDC_HandleTypeDef*)hUsbDeviceFS.pClassData;
    if (hcdc == NULL || hcdc->TxState == 0) {
        break; // Đã truyền xong
    }
    if (HAL_GetTick() - start_t > 50) {
        break; // Timeout tránh lockup board
    }
    HAL_Delay(1); // Nhường CPU
}
```

---

## 3. Tác động cực kỳ lớn của chế độ Debug (`-O0`) lên Audio Pipeline

### Triệu chứng
Mô hình AI hoạt động rất kém nhạy với tiếng Anh, thường xuyên nhận dạng nhầm tiếng Anh thành từ khóa tiếng Việt (`vung_oi_mo_ra_vn`) với độ tự tin rất cao (>90%), mặc dù mô hình đã được huấn luyện tốt trên Edge Impulse.

### Nguyên nhân
* **Độ trễ do thiếu tối ưu hóa:** Ở chế độ Debug (`-O0`), trình biên dịch giữ lại toàn bộ cấu trúc lệnh thô để hỗ trợ gỡ lỗi. Điều này khiến tác vụ tính toán DSP (trích xuất MFCC) ngốn tới **390 ms** và tác vụ Neural Network ngốn **35 ms** (tổng cộng block luồng chính **425 ms**).
* **Biến dạng dữ liệu trong Ring Buffer:** Trong 425 ms chip bị block này, ngắt DMA của microphone vẫn chạy ở mức ưu tiên cao và liên tục nạp dữ liệu âm thanh mới đè vào Ring Buffer tuần hoàn (độ dài 2.5s). Vì con trỏ ghi liên tục di chuyển trong khi thuật toán tính toán DSP đang đọc dữ liệu kéo dài suốt 390 ms, **dữ liệu âm thanh nạp vào mô hình bị cắt vụn, đứt quãng và méo tiếng nghiêm trọng**. Model nhận dạng âm thanh méo mó này và đưa ra kết quả đoán sai nhãn.

### Giải pháp kỹ thuật
1. **Luôn chạy bản Release (`-Os`) khi deploy:** Chế độ Release kích hoạt tối ưu hóa phần cứng và tập lệnh Cortex-M4, giúp giảm tổng thời gian tính toán nhận dạng từ **425 ms xuống dưới 40 ms** (nhanh gấp hơn 10 lần). Với trễ < 40 ms, con trỏ ghi dịch chuyển rất ít, giữ cho dữ liệu âm thanh nạp vào mô hình nguyên vẹn, sạch sẽ, đảm bảo độ chính xác thiết kế của mô hình AI.
2. **Kiểm tra thông số timing:** Luôn quan sát thông số timing in ra trên dòng log `INF: ... (dsp:XXms nn:YYms)`. Nếu tổng `dsp` + `nn` vượt quá 50ms, cần kiểm tra lại cấu hình tối ưu hóa compiler.
