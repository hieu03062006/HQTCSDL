# Hướng dẫn chạy Demo — Đánh giá thiết kế chỉ mục MongoDB vs MySQL (InnoDB)

Tài liệu này hướng dẫn từng bước cách chuẩn bị môi trường và chạy toàn bộ phần demo benchmark so sánh hiệu năng chỉ mục (Index) giữa **MongoDB** và **MySQL (InnoDB)** trên nhánh này.

Các thí nghiệm gồm 2 nhóm chính:
- **E1, E2, E3:** Đo hiệu năng **truy vấn đọc** với các cấu hình chỉ mục khác nhau (không chỉ mục, chỉ mục đơn, chỉ mục kết hợp và thứ tự cột) trên bộ dữ liệu **100.000** và **300.000** đơn hàng.
- **E4, E5:** Đo hiệu năng **truy vấn tổng hợp (E4)**, **chi phí ghi `INSERT`/`UPDATE` và dung lượng chỉ mục (E5)** trên 3 cỡ dữ liệu: **20.000**, **100.000** và **300.000** đơn hàng.

---

## Cấu trúc thư mục chính

```text
.
├── CHAY_E1_E2_E3.cmd                       # File chạy nhanh tự động toàn bộ E1, E2, E3
├── load_data.py                            # Script nạp dữ liệu mẫu cho E1, E2, E3
├── run_e1_e2_e3_100k.py / _300k.py         # Script chạy benchmark E1, E2, E3
├── plot_charts_100k.py / _300k.py          # Script vẽ biểu đồ kết quả E1, E2, E3
├── results/E1_E2_E3/                       # Nơi lưu kết quả CSV, EXPLAIN và biểu đồ E1–E3
└── demo và kết quả thí nghiệm E4 E5/
    ├── demo 20k/                           # Dữ liệu & file chạy E4, E5 (20.000 đơn)
    ├── demo 100k/                          # Dữ liệu & file chạy E4, E5 (100.000 đơn)
    ├── demo 300k/                          # Dữ liệu & file chạy E4, E5 (300.000 đơn)
    └── Kết quả demo/                       # Kết quả mẫu đã chạy sẵn để tham khảo
```

---

## Bước 1: Chuẩn bị môi trường (chỉ cần làm 1 lần)

Trước khi chạy bất kỳ file demo nào, hãy đảm bảo máy tính (Windows) đã đáp ứng đủ 4 điều kiện sau:

1. **Cài đặt Python 3** (khuyên dùng **Python 3.10 trở lên**):
   - Khi cài đặt, nhớ tích vào ô **`Add Python to PATH`**.
   - Kiểm tra nhanh bằng cách mở **Command Prompt (`cmd`)** và gõ:
     ```bat
     py -3 --version
     ```
     (Nếu hiện phiên bản Python, ví dụ `Python 3.10.x`, là đã sẵn sàng.)

2. **Cài đặt và BẬT dịch vụ MySQL 8**:
   - Chạy local tại `localhost:3306` với tài khoản `root` (nhớ sẵn mật khẩu `root` của bạn).
   - Cách kiểm tra/bật trên Windows: nhấn `Win + R` → gõ `services.msc` → tìm **`MySQL80`** → nếu chưa chạy, bấm chuột phải chọn **Start**.

3. **Cài đặt và BẬT dịch vụ MongoDB**:
   - Chạy local tại `localhost:27017` (mặc định không cần mật khẩu).
   - Cách kiểm tra/bật trên Windows: mở `services.msc` → tìm **`MongoDB Server`** → nếu chưa chạy, bấm chuột phải chọn **Start**.

4. **Kiểm tra dung lượng ổ đĩa**:
   - Nên để trống ít nhất vài GB ổ cứng, đặc biệt khi chạy bộ dữ liệu **300.000 đơn hàng** (thí nghiệm E5 tạo tới 12 bảng/collection sạch để đo độc lập).

> **Lưu ý về thư viện Python:** Bạn **không cần** cài tay các thư viện (`pymongo`, `mysql-connector-python`, `matplotlib`, `numpy`). Các file `.cmd` sẽ tự động kiểm tra và cài qua `pip` ở lần chạy đầu tiên (cần có kết nối Internet).

---

## Bước 2: Chạy demo thí nghiệm E1, E2, E3

### Cách 1: Chạy tự động bằng 1 cú bấm đúp (Khuyên dùng)

1. Mở thư mục gốc của dự án, bấm đúp chuột vào file **`CHAY_E1_E2_E3.cmd`**.
2. Khi cửa sổ dòng lệnh hiện ra và hỏi:
   ```text
   Chon so ban ghi 100000 hoac 300000 [100000]:
   ```
   - Gõ `100000` hoặc `300000` rồi nhấn **Enter** (nếu chỉ nhấn **Enter**, chương trình mặc định chọn `100000`).
3. Tiếp theo, nhập mật khẩu MySQL của user `root` rồi nhấn **Enter**:
   ```text
   Nhap mat khau MySQL cua user root:
   ```
4. Chờ chương trình tự động thực hiện lần lượt 3 bước:
   - **Nạp dữ liệu (`load_data.py`):** Đọc file CSV/JSONL trong `demo 100k` hoặc `demo 300k` rồi nạp vào database `dbms_index_lab` trên cả MongoDB và MySQL. *(Lưu ý: bảng/collection `orders` cũ trong `dbms_index_lab` sẽ bị xóa và tạo lại.)*
   - **Chạy benchmark (`run_e1_e2_e3_100k.py` hoặc `run_e1_e2_e3_300k.py`):** Thực thi các truy vấn E1–E3, đo thời gian và xuất kế hoạch thực thi (`EXPLAIN`).
   - **Vẽ biểu đồ (`plot_charts_100k.py` hoặc `plot_charts_300k.py`):** Tự động sinh biểu đồ so sánh từ dữ liệu vừa đo.
5. Khi màn hình báo **`HOAN TAT. Ket qua va bieu do nam trong thu muc results\E1_E2_E3`**, nhấn phím bất kỳ để đóng cửa sổ.

**Xem kết quả ở đâu?**
Mở thư mục `results/E1_E2_E3/`:
- `summary_100k.csv` (bản 100k) hoặc `summary.csv` (bản 300k): Bảng thống kê tổng hợp.
- `raw_timings_100k.csv` / `raw_timings.csv`: Thời gian chi tiết từng lượt chạy.
- `chart_E1*.png`, `chart_E2*.png`, `chart_E3*.png`: Biểu đồ so sánh MongoDB và MySQL.
- `explain/`: Các file kế hoạch thực thi (`EXPLAIN`) của từng truy vấn.

> **Lưu ý:** Chạy lại cùng cỡ dữ liệu sẽ **ghi đè** lên các file kết quả cũ trong `results/E1_E2_E3/`.

---

### Cách 2: Chạy thủ công từng bước bằng dòng lệnh

Nếu bạn muốn tự chạy riêng từng bước (ví dụ chỉ nạp lại dữ liệu, hoặc chỉ vẽ lại biểu đồ), mở **Command Prompt (`cmd`)** tại thư mục gốc và chạy:

**Với bộ 100.000 đơn hàng:**
```bat
set MYSQL_PASSWORD=mat_khau_mysql_cua_ban
py -3 load_data.py 100000
py -3 run_e1_e2_e3_100k.py
py -3 plot_charts_100k.py
```

**Với bộ 300.000 đơn hàng:**
```bat
set MYSQL_PASSWORD=mat_khau_mysql_cua_ban
py -3 load_data.py 300000
py -3 run_e1_e2_e3_300k.py
py -3 plot_charts_300k.py
```

*(Nếu dùng **PowerShell** thay vì `cmd`, thay dòng `set MYSQL_PASSWORD=...` bằng `$env:MYSQL_PASSWORD="mat_khau_mysql_cua_ban"`.)*

---

## Bước 3: Chạy demo thí nghiệm E4 và E5

Khác với E1–E3, các script E4 và E5 **tự tạo database mới** cho mỗi lần chạy (tên có gắn thời gian) và tự nạp dữ liệu riêng, nên không cần chạy `load_data.py` trước và cũng không ảnh hưởng đến database `dbms_index_lab`.

### Các bước thực hiện

1. Mở thư mục **`demo và kết quả thí nghiệm E4 E5/`**.
2. Chọn thư mục cỡ dữ liệu bạn muốn chạy *(gợi ý: nếu mới chạy lần đầu, nên thử **`demo 20k`** trước vì chạy nhanh nhất để kiểm tra môi trường)*:

   | Cỡ dữ liệu | Thư mục | Chạy gộp tất cả (E4 + E5) | Chạy lẻ từng phần |
   | :--- | :--- | :--- | :--- |
   | **20.000 đơn** | `demo 20k` | `CHAY_E4_E5_20000.cmd` | `CHAY_E4_MYSQL.cmd`, `CHAY_E4_MONGO.cmd`, `CHAY_E5.cmd` |
   | **100.000 đơn** | `demo 100k` | *(không có file gộp — chạy lẻ từng file)* | `CHAY_E4_MySQL.cmd`, `CHAY_E4_MONGO.cmd`, `CHAY_E5.cmd` |
   | **300.000 đơn** | `demo 300k` | `CHAY_TAT_CA.cmd` | `CHAY_E4_MYSQL.cmd`, `CHAY_E4_MONGO.cmd`, `CHAY_E5.cmd` |

3. Bấm đúp chuột vào file `.cmd` tương ứng.
4. Nhập thông tin kết nối khi được hỏi:
   - Với các bài có MySQL (**E4 MySQL**, **E5**, hoặc file chạy gộp): nhập user **`root`** và **mật khẩu MySQL** rồi nhấn **Enter**.
   - Với **E4 MongoDB**: tự kết nối `localhost:27017`, không cần nhập mật khẩu.
5. Chờ chương trình chạy xong hoàn toàn (không tắt ngang cửa sổ `cmd`):
   - **E4:** Chạy 40 lượt đo (2 hệ quản trị × 2 cấu hình × 10 lượt).
   - **E5:** Chạy 120 lượt đo (2 hệ quản trị × 3 cấu hình × 2 thao tác `INSERT`/`UPDATE` × 10 lượt).
   - Mỗi phép đo đều có **3 lượt warm-up** trước khi ghi nhận **10 lượt chính thức**.
   - **Lưu ý quan trọng khi chạy E5:** Trên MongoDB, chương trình sẽ **chủ động chờ 65 giây** trước khi đo dung lượng của mỗi cấu hình chỉ mục để WiredTiger xả dữ liệu xuống đĩa. Lúc này màn hình có vẻ đứng yên — đây là hành vi bình thường, **không phải bị treo**.
6. Khi chạy xong, kết quả sẽ nằm ngay trong thư mục `demo ...` bạn vừa chạy, gồm các thư mục **`ket_qua_*`** và các file nén **`.zip`** tương ứng (`summary.csv`, `raw_timings.csv`, `storage.csv`, thông tin chỉ mục và môi trường).

> **Tham khảo kết quả có sẵn:** Bạn có thể xem trước kết quả của các lần chạy mẫu trong thư mục `demo và kết quả thí nghiệm E4 E5/Kết quả demo/`.

---

## Bước 4: Khắc phục lỗi thường gặp

| Lỗi / Hiện tượng | Nguyên nhân & Cách xử lý |
| :--- | :--- |
| `ServerSelectionTimeoutError` hoặc không kết nối được MongoDB | Dịch vụ MongoDB chưa chạy. Mở `services.msc` → tìm **MongoDB Server** → bấm **Start**, rồi chạy lại. |
| `Can't connect to MySQL server on 'localhost:3306'` | Dịch vụ MySQL chưa chạy. Mở `services.msc` → tìm **MySQL80** → bấm **Start**, rồi chạy lại. |
| `Access denied for user 'root'` | Nhập sai mật khẩu MySQL. Chạy lại và nhập đúng mật khẩu tài khoản `root`. |
| `MongoDB đang có X bản ghi, cần đúng N bản ghi` | Chưa nạp đúng bộ dữ liệu cho E1–E3 (ví dụ đang có 100k nhưng chạy script 300k). Chạy lại `CHAY_E1_E2_E3.cmd` hoặc `py -3 load_data.py 100000` / `300000`. |
| `'py' is not recognized as an internal or external command` | Python chưa được thêm vào biến môi trường `PATH`. Cài lại Python 3 và nhớ tích **`Add Python to PATH`**, sau đó mở lại cửa sổ `cmd`. |
| Chạy `CHAY_E5.cmd` thấy dừng khoảng 1 phút ở phần MongoDB | Bình thường — script chờ 65 giây mỗi cấu hình để đo dung lượng chính xác, hãy đợi chương trình tự chạy tiếp. |
