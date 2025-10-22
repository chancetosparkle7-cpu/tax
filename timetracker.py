# ===== Self-Development Time Tracker for Google Colab =====
# Made for: study / exercise / reading etc.

import os
import time
import uuid
from datetime import datetime, timedelta, date
from collections import defaultdict

import pandas as pd
import matplotlib.pyplot as plt
from IPython.display import display, clear_output
import ipywidgets as w

# ---------- 저장 경로 설정 ----------
BASE_DIR = "/content/drive/MyDrive/time_tracker"
os.makedirs(BASE_DIR, exist_ok=True)
LOG_PATH = os.path.join(BASE_DIR, "logs.csv")

# ---------- 유틸 ----------
def now():
    return datetime.now()

def today_str(dt=None):
    dt = dt or now()
    return dt.strftime("%Y-%m-%d")

def load_logs():
    if os.path.exists(LOG_PATH):
        df = pd.read_csv(LOG_PATH, parse_dates=["start_time","end_time"])
        return df
    else:
        return pd.DataFrame(columns=["id","activity","note","start_time","end_time","minutes","date"])

def save_logs(df):
    df.to_csv(LOG_PATH, index=False)

def ensure_df(df):
    cols = ["id","activity","note","start_time","end_time","minutes","date"]
    for c in cols:
        if c not in df.columns:
            df[c] = None
    return df[cols]

# ---------- 상태 ----------
STATE = {
    "running": False,
    "session_id": None,
    "activity": None,
    "note": "",
    "start_time": None,
}

# ---------- 초기 데이터 ----------
DEFAULT_ACTIVITIES = ["공부", "운동", "독서"]
if os.path.exists(os.path.join(BASE_DIR, "activities.txt")):
    with open(os.path.join(BASE_DIR, "activities.txt"), "r", encoding="utf-8") as f:
        activities = [line.strip() for line in f if line.strip()]
    if not activities:
        activities = DEFAULT_ACTIVITIES.copy()
else:
    activities = DEFAULT_ACTIVITIES.copy()

# ---------- 위젯 ----------
dd_activity = w.Dropdown(options=activities, description="활동", layout=w.Layout(width="300px"))
txt_new_activity = w.Text(placeholder="예) 글쓰기", description="활동추가", layout=w.Layout(width="300px"))
btn_add_activity = w.Button(description="추가", button_style="")
txt_note = w.Text(placeholder="메모(선택)", description="메모", layout=w.Layout(width="400px"))

btn_start = w.Button(description="▶ 시작", button_style="success")
btn_stop = w.Button(description="■ 종료", button_style="danger", disabled=True)

btn_today = w.Button(description="오늘 요약", button_style="")
btn_week = w.Button(description="주간 요약", button_style="")
btn_plot_week = w.Button(description="주간 그래프", button_style="")

out_status = w.Output()
out_table = w.Output()
out_plot = w.Output()

# ---------- 로직 ----------
def add_activity(_):
    name = txt_new_activity.value.strip()
    if not name:
        with out_status:
            print("활동명을 입력하세요.")
        return
    if name in dd_activity.options:
        with out_status:
            print(f"이미 존재하는 활동: {name}")
        txt_new_activity.value = ""
        return
    opts = list(dd_activity.options) + [name]
    dd_activity.options = opts
    dd_activity.value = name
    txt_new_activity.value = ""
    with open(os.path.join(BASE_DIR, "activities.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(opts))
    with out_status:
        print(f"활동 추가: {name}")

def start_session(_):
    if STATE["running"]:
        with out_status:
            print("이미 실행 중입니다. 먼저 종료를 눌러주세요.")
        return
    STATE["running"] = True
    STATE["session_id"] = str(uuid.uuid4())
    STATE["activity"] = dd_activity.value
    STATE["note"] = txt_note.value.strip()
    STATE["start_time"] = now()
    btn_start.disabled = True
    btn_stop.disabled = False
    with out_status:
        clear_output()
        print(f"시작: {STATE['activity']} | {STATE['start_time'].strftime('%H:%M:%S')}")

def stop_session(_):
    if not STATE["running"]:
        with out_status:
            print("진행 중인 세션이 없습니다.")
        return
    end = now()
    duration_min = round((end - STATE["start_time"]).total_seconds() / 60, 2)

    # 로그 적재
    df = load_logs()
    rec = {
        "id": STATE["session_id"],
        "activity": STATE["activity"],
        "note": STATE["note"],
        "start_time": STATE["start_time"],
        "end_time": end,
        "minutes": duration_min,
        "date": today_str(STATE["start_time"]),
    }
    df = pd.concat([df, pd.DataFrame([rec])], ignore_index=True)
    df = ensure_df(df)
    save_logs(df)

    with out_status:
        clear_output()
        print(f"종료: {STATE['activity']} | {duration_min}분 기록됨")

    # 상태 초기화
    STATE["running"] = False
    STATE["session_id"] = None
    STATE["activity"] = None
    STATE["note"] = ""
    STATE["start_time"] = None
    btn_start.disabled = False
    btn_stop.disabled = True
    txt_note.value = ""

def summarize_day(target_date=None):
    target_date = target_date or today_str()
    df = load_logs()
    if df.empty:
        return pd.DataFrame(columns=["activity", "total_minutes"])
    day_df = df[df["date"] == target_date]
    if day_df.empty:
        return pd.DataFrame(columns=["activity", "total_minutes"])
    summary = (day_df.groupby("activity")["minutes"]
               .sum()
               .reset_index()
               .rename(columns={"minutes":"total_minutes"})
               .sort_values("total_minutes", ascending=False))
    return summary

def summarize_week(ref=None):
    # 이번 주(월~일) 합계
    ref = ref or now()
    # 월요일 시작
    monday = (ref - timedelta(days=ref.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    sunday = monday + timedelta(days=6, hours=23, minutes=59, seconds=59)
    df = load_logs()
    if df.empty:
        return pd.DataFrame(columns=["date","activity","total_minutes"])
    week_df = df[(df["start_time"] >= monday) & (df["start_time"] <= sunday)]
    if week_df.empty:
        return pd.DataFrame(columns=["date","activity","total_minutes"])
    # 날짜별, 활동별 합계
    week_df["date"] = week_df["start_time"].dt.strftime("%Y-%m-%d")
    summary = (week_df.groupby(["date","activity"])["minutes"]
               .sum().reset_index()
               .rename(columns={"minutes":"total_minutes"})
               .sort_values(["date","total_minutes"], ascending=[True, False]))
    return summary

def show_today(_):
    with out_table:
        clear_output()
        df = summarize_day()
        if df.empty:
            print("오늘 기록이 없습니다.")
        else:
            display(df.style.format({"total_minutes":"{:.1f}"}))
            print(f"총합: {df['total_minutes'].sum():.1f}분")

def show_week(_):
    with out_table:
        clear_output()
        df = summarize_week()
        if df.empty:
            print("이번 주 기록이 없습니다.")
        else:
            display(df.style.format({"total_minutes":"{:.1f}"}))

def plot_week(_):
    with out_plot:
        clear_output()
        df = summarize_week()
        if df.empty:
            print("이번 주 기록이 없습니다.")
            return
        # 활동별 총합 (주간)
        weekly = df.groupby("activity")["total_minutes"].sum().sort_values(ascending=False)
        plt.figure(figsize=(6,4))
        weekly.plot(kind="bar")
        plt.title("이번 주 활동별 총합(분)")
        plt.xlabel("활동")
        plt.ylabel("분")
        plt.grid(axis="y")
        plt.tight_layout()
        plt.show()

# ---------- 이벤트 연결 ----------
btn_add_activity.on_click(add_activity)
btn_start.on_click(start_session)
btn_stop.on_click(stop_session)
btn_today.on_click(show_today)
btn_week.on_click(show_week)
btn_plot_week.on_click(plot_week)

# ---------- UI 렌더 ----------
title = w.HTML("<h3>?? 자기 계발 시간 트래커</h3>")
row1 = w.HBox([dd_activity, txt_new_activity, btn_add_activity])
row2 = w.HBox([txt_note])
row3 = w.HBox([btn_start, btn_stop, btn_today, btn_week, btn_plot_week])

box = w.VBox([title, row1, row2, row3, out_status, out_table, out_plot])
display(box)

# 안내 메시지
print(f"로그 파일: {LOG_PATH}")
if not os.path.exists(LOG_PATH):
    save_logs(load_logs())
    print("처음 사용 시작! 기록은 종료 버튼을 누르면 저장됩니다.")
else:
    print("이전에 저장된 기록을 계속 사용합니다.")
