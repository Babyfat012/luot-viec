# Lướt Việc

App lướt tin tuyển dụng như TikTok: học gu người dùng rồi xếp hạng tin hợp. Mọi cấp bậc, mọi ngành, ra mắt với dân tech trước.

- `etl/`: gom và chuẩn hóa tin (đã chạy được, mô tả bên dưới).
- `design/`: 11 màn hình từ Stitch và `design-system.md`. Mở `design/onboarding/Onboarding.html` bằng trình duyệt (cần mạng).
- `app/`: chọn gu, màn Lướt và Đã lưu, chạy trên máy cá nhân. `python3 -m app` rồi mở http://127.0.0.1:8000.

## Lộ trình

1. Tải ITviec và API công ty: `python3 -m etl run --sites itviec,ats`. Kiểm tra bằng `python3 -m etl report`.
2. (xong) Màn Lướt chạy với bảng `jobs`: vuốt, lưu, bỏ qua, xem chi tiết.
3. (xong) Xếp hạng bằng điểm theo kỹ năng, cấp bậc, nơi làm và lịch sử lưu/bỏ qua.
4. Tải nốt JobsGO, VietnamWorks; rút kỹ năng từ mô tả cho JobsGO và API công ty (hai nguồn này không có sẵn).
5. Đặt lịch chạy ETL mỗi ngày.

## ETL

Gom tin tuyển ở Việt Nam, đưa về một dạng, gộp tin trùng, cho app đọc từ một bảng duy nhất.

```text
JobsGO, VietnamWorks, ITviec, API công ty
        │  extract    robots.txt, 1 request/2s mỗi nguồn, chỉ tải tin mới
        ▼
       raw            dữ liệu gốc (gzip), đã che số điện thoại và email
        │  transform  lương về VND/tháng, tên tỉnh, cấp bậc, số tháng kinh nghiệm
        ▼
       stg            mỗi dòng một tin của một nguồn
        │  load       gộp tin trùng, kiểm tra chất lượng, thay bảng trong một transaction
        ▼
       jobs           app đọc bảng này
```

## Chạy

```bash
python3 -m etl run                      # cả 3 bước
python3 -m etl extract --sites itviec   # từng bước, từng nguồn
python3 -m etl transform && python3 -m etl load   # sửa luật xong thì chạy lại, không cần tải lại
python3 -m etl report
python3 -m unittest discover -s tests -t .
```

Chỉ dùng thư viện chuẩn của Python 3.12+. Dữ liệu ở `data/jobs.db` (SQLite). Đứt giữa chừng thì chạy lại, nó làm tiếp.

## Khi nào nó tự dừng

- Nguồn trả 401/403/429/503 hoặc trang chờ: dừng nguồn đó, không vượt chặn.
- Danh sách tin tụt quá nửa: không đụng DB, tránh đóng nhầm hàng loạt.
- 20 tin liền đọc hỏng, hoặc hơn 5% tin chuẩn hóa hỏng: dừng, giữ dữ liệu cũ.
- Bảng `jobs` mới tụt quá nửa: giữ bảng cũ.

Mỗi lượt ghi vào bảng `runs`.

## Thêm nguồn

Có sitemap: thêm một mục vào `SITES` trong `etl/sources.py`. Công ty dùng Greenhouse, Lever, Ashby, SmartRecruiters: thêm một dòng vào `BOARDS`.

## Giới hạn sử dụng dữ liệu

VietnamWorks và ITviec cấm sao chép nội dung trong điều khoản. Bộ này chỉ để học trên máy cá nhân: **không đăng `data/` lên đâu**.
Muốn mở app công khai thì phải xin phép từng nguồn. LinkedIn cấm bot nên không có trong danh sách.
