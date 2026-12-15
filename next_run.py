"""預約下一次簽到（只在 GitHub Actions 裡使用）。

GitHub 的排程（cron）常常延遲好幾個小時或整個漏掉，所以每次簽到完，就啟動下一次執行，
讓它先停在「倒數計時」的環境（Settings → Environments，名稱 wait-分鐘數）等時間到再簽到。
等待期間不佔用主機。沒有設定這種環境時什麼都不做，只靠 cron。
"""
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

TAIPEI = timezone(timedelta(hours=8))
TARGET = (12, 5)  # 希望每天簽到的台灣時間（時, 分）
SHORTEST = 60  # 不使用短於 60 分鐘的計時，避免一直重複執行
WORKFLOW = "checkin.yml"


def gh(*args) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True, encoding="utf-8").stdout


def minutes_to_target(now: datetime) -> int:
    """距離下一個目標時間還有幾分鐘；不到一小時就算明天的。"""
    target = now.replace(hour=TARGET[0], minute=TARGET[1], second=0, microsecond=0)
    while target - now < timedelta(minutes=SHORTEST):
        target += timedelta(days=1)
    return int((target - now).total_seconds() // 60)


def pick(timers, remaining: int):
    """選不會超過目標時間的最長計時；提早到的話會先簽到，再接著等到目標時間。"""
    usable = sorted(t for t in timers if t >= SHORTEST)
    fitting = [t for t in usable if t <= remaining]
    return fitting[-1] if fitting else (usable[0] if usable else None)


def real_timers(environments) -> list:
    """只採用「名稱寫的分鐘數」與「實際設定的等待時間」一致的環境。"""
    found = []
    for env in environments:
        m = re.fullmatch(r"wait-(\d+)", env["name"])
        waits = [r.get("wait_timer") for r in env.get("protection_rules", []) if r.get("type") == "wait_timer"]
        if m and waits == [int(m[1])]:
            found.append(int(m[1]))
    return found


def main() -> int:
    repo, run_id = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_RUN_ID"]
    timer = os.environ.get("TIMER", "").strip()
    now = datetime.now(timezone.utc)

    if timer:  # 這次本身就是預約來的：確認真的有等到，否則停止，避免無限重複
        m = re.fullmatch(r"wait-(\d+)", timer)
        created = json.loads(gh("api", f"repos/{repo}/actions/runs/{run_id}"))["created_at"]
        waited = (now - datetime.fromisoformat(created.replace("Z", "+00:00"))).total_seconds() / 60
        if not m or waited < int(m[1]):
            print(f"::error::計時環境「{timer}」沒有真的等待（只過了 {waited:.0f} 分鐘），停止預約下一次。")
            return 1

    for status in ("waiting", "queued", "pending"):
        runs = json.loads(gh("api", f"repos/{repo}/actions/workflows/{WORKFLOW}/runs?status={status}&event=workflow_dispatch"))
        if any(str(r["id"]) != run_id for r in runs["workflow_runs"]):
            print("已經有一次預約在等待，不用再預約。")
            return 0

    environments = json.loads(gh("api", f"repos/{repo}/environments?per_page=100"))["environments"]
    remaining = minutes_to_target(now.astimezone(TAIPEI))
    minutes = pick(real_timers(environments), remaining)
    if minutes is None:
        print("::notice::沒有設定倒數計時環境，下一次只能靠 GitHub 的排程。設定方式請看 README。")
        return 0

    gh("workflow", "run", WORKFLOW, "-R", repo, "--ref", os.environ["GITHUB_REF_NAME"], "-f", f"timer=wait-{minutes}")
    due = (now.astimezone(TAIPEI) + timedelta(minutes=minutes)).strftime("%m/%d %H:%M")
    print(f"::notice::已預約下一次簽到：台灣時間 {due} 左右")
    time.sleep(20)  # 等這筆預約出現在清單裡，避免同時執行的另一次重複預約
    return 0


if __name__ == "__main__":
    sys.exit(main())
