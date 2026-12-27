# Lướt Việc

App lướt tin tuyển dụng như TikTok: học gu người dùng rồi xếp hạng tin hợp. Mọi cấp bậc, mọi ngành, ra mắt với dân tech trước.

- `etl/`: gom và chuẩn hóa tin (đã chạy được, mô tả bên dưới).
- `design/v2/`: 21 màn đang dùng (nền sáng, kiểu app dating) và `design-system.md`. Các thư mục còn lại trong `design/` là bản tối cũ.
- `app/`: Lướt, Khám phá, Theo dõi ứng tuyển, Tôi. Chạy trên máy cá nhân. Gu, tin đã lưu và ghi chú nằm trong `data/user.db`, nên sao lưu file này. `python3 -m app` rồi mở http://127.0.0.1:8000.

## Lộ trình

Hiện chỉ dùng trên máy cá nhân. Mở công khai thì phải giải quyết điều khoản của từng nguồn trước.

1. (xong) Dữ liệu: đọc số năm kinh nghiệm từ mô tả, sửa cấp bậc và nơi làm, dò kỹ năng cho nguồn không có sẵn.
2. (xong) Pipeline Airflow chạy mỗi ngày.
3. Tải nốt VietnamWorks, JobsGO, ITviec.
4. (xong) App: lọc và xếp hạng trên toàn bộ tin, Khám phá, Tôi, lý do bỏ qua, theo dõi ứng tuyển.
5. (đang làm) Dùng trên điện thoại qua Tailscale.
6. Mở cho người khác: đăng nhập, triển khai, điều khoản nguồn tin.

## Mở trên điện thoại

Máy tính phải bật. Điện thoại và máy tính đăng nhập cùng một tài khoản Tailscale.

1. Cài app Tailscale trên điện thoại, đăng nhập, bật kết nối.
2. Trên máy tính: `sudo tailscale serve --bg 8000`. Lần đầu nó in ra một link để bật HTTPS, mở link đó và đồng ý.
3. Chạy `python3 -m app --tailscale`, rồi mở địa chỉ `https://...ts.net` nó in ra bằng trình duyệt trên điện thoại.
4. Chọn "Thêm vào màn hình chính".

App chỉ nhận đúng tài khoản Tailscale của máy này. Tắt: `sudo tailscale serve --https=443 off`. Đừng dùng `tailscale funnel`, lệnh đó mở ra internet.

## Pipeline Airflow

```text
extract_itviec, extract_ats, extract_vietnamworks, extract_jobsgo  ->  transform  ->  load  ->  report
```

```bash
# Cài lần đầu
uv venv --python 3.12 pipeline/.venv
uv pip install --python pipeline/.venv/bin/python "apache-airflow==3.4.1" --constraint https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-3.12.txt

pipeline/start.sh                             # mở Airflow, giao diện ở http://127.0.0.1:8080
pipeline/start.sh dags list-runs luot_viec    # xem các lượt chạy
```

- Tài khoản `admin`, mật khẩu nằm trong `pipeline/home/simple_auth_manager_passwords.json.generated`.
- Chạy lúc 6 giờ sáng. Airflow tắt lúc đó thì lần mở sau nó chạy bù một lượt, **kể cả khi vừa bật DAG**.
- Một nguồn lỗi: tin của các nguồn khác vẫn vào app, lượt chạy báo đỏ.
- Bấm Trigger để chạy tay, chọn số tin tối đa và nguồn. ITviec luôn tối đa 50 tin mỗi lượt vì từng trả 503.

## ETL

Gom tin tuyển ở Việt Nam, đưa về một dạng, gộp tin trùng, cho app đọc từ một bảng duy nhất.

```text
JobsGO, VietnamWorks, ITviec, API công ty
        │  extract    robots.txt, 1 request/2s mỗi nguồn (ITviec 5s), chỉ tải tin mới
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

## Đọc tin bằng Qwen

`etl/llm.sh` cho Qwen trên FPT Cloud đọc từng tin: tóm tắt, yêu cầu bắt buộc, điểm cộng, kỹ năng, "Để ý". Kết quả nằm ở bảng `llm`, `etl load` không đụng tới. App dùng kết quả này nếu có, không thì dùng `app/digest.py`.

- Chỉ gửi nội dung tin tuyển dụng. Yêu cầu, số năm và "Để ý" phải kèm câu trích có thật trong tin, không có thì bị loại. Câu trích đúng vẫn có thể bị hiểu sai.
- Tự dừng lúc 23:00 ngày 28/12/2026 hoặc khi giá khác $0. Chưa đọc được giá thì ngừng gọi, 5 phút sau xem lại.
- Chạy lại là làm tiếp, chỉ đọc tin mới hoặc tin đã đổi nội dung.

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
