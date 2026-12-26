"""Mỗi ngày 6 giờ sáng: tải tin mới -> chuẩn hóa -> gộp vào bảng jobs -> báo cáo.

Airflow chỉ lo lịch, thứ tự và báo lỗi. Mỗi task là một lệnh `python3 -m etl ...`, chạy tay cũng được.
Không tự thử lại: nguồn vừa chặn thì để yên tới lượt sau, ETL tự tải tiếp từ chỗ dừng.
"""
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG, Param

REPO = str(Path(__file__).resolve().parents[2])
CAP = {"itviec": 50, "ats": 10**6, "vietnamworks": 10**6, "jobsgo": 10**6}  # trần mỗi lượt của riêng từng nguồn

with DAG(
    "luot_viec",
    description="Gom tin tuyển dụng cho Lướt Việc",
    doc_md=__doc__,
    schedule="0 6 * * *",
    start_date=pendulum.datetime(2026, 12, 26, tz="Asia/Ho_Chi_Minh"),
    catchup=False,
    max_active_runs=1,
    params={
        "limit": Param(3000, type="integer", minimum=1, description="Số tin tối đa mỗi nguồn trong lượt này. ITviec luôn tối đa 50."),
        "sites": Param(list(CAP), type="array", items={"type": "string", "enum": list(CAP)}, description="Các nguồn cần tải. Bỏ bớt để tạm tắt nguồn."),
    },
) as dag:
    extracts = [
        BashOperator(
            task_id=f"extract_{site}",
            # systemd-inhibit: máy không ngủ trong lúc tải. exit 99: Airflow hiểu là bỏ qua task
            bash_command=f"{{% if '{site}' not in params.sites %}}exit 99{{% endif %}}\n"
                         f"systemd-inhibit --what=idle:sleep --why='Lướt Việc đang tải tin' python3 -u -m etl extract --sites {site} --limit {{{{ [params.limit, {cap}] | min }}}}",
            cwd=REPO,
            execution_timeout=timedelta(hours=6),
        )
        for site, cap in CAP.items()
    ]
    # all_done: một nguồn lỗi thì tin của các nguồn khác vẫn vào app
    transform = BashOperator(task_id="transform", bash_command="python3 -u -m etl transform", cwd=REPO, trigger_rule="all_done")
    load = BashOperator(task_id="load", bash_command="python3 -u -m etl load", cwd=REPO)
    # Task cuối quyết định màu của cả lượt: có nguồn nào lỗi thì report không chạy và lượt báo đỏ
    report = BashOperator(task_id="report", bash_command="python3 -u -m etl report", cwd=REPO, trigger_rule="none_failed")

    extracts >> transform >> load >> report
    extracts >> report
