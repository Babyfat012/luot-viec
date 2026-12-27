#!/usr/bin/env bash
# Đọc tin bằng Qwen tới khi hết free: tech trước, rồi từng mẻ ngành khác, tin mới đăng trước. Chạy lại là làm tiếp.
cd "$(dirname "$0")/.." || exit 1
read_jobs() {
  uv run --no-project --with openai==3.76.1 --with httpx2==2.18.2 --env-file ~/eonsr/fpt-cloud-free/.env python -u -m etl.llm "$@"
  case $? in
    3) echo "dừng hẳn"; exit 0 ;;                                   # tới giờ hẹn hoặc giá khác $0
    4) echo "chưa đọc được giá, 5 phút nữa xem lại"; sleep 300 ;;   # chưa biết giá thì không gọi model
  esac
}
while true; do
  read_jobs --fields software,data,security,design
  read_jobs --limit 500
  sleep 60
done
