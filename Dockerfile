# Một image cho cả app lẫn ETL: code chỉ dùng thư viện chuẩn nên không cần pip install
FROM python:3.14-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 TZ=Asia/Ho_Chi_Minh
WORKDIR /srv
COPY etl/ etl/
COPY app/ app/
# Dữ liệu không nằm trong image, nó được gắn vào /srv/data từ PVC
RUN mkdir data && chown 1000:1000 data
USER 1000:1000
CMD ["python3", "-m", "app"]
