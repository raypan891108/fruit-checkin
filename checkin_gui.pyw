"""來種水果吧！每日自動簽到 — 圖形介面

打包後雙擊 FruitCheckin.exe 即可開啟；原始碼版則雙擊「開啟簽到工具.bat」。
- 輸入遊戲 ID（多個用逗號或空格分隔）與每天簽到的時間
- 「儲存並設定排程」會在 Windows 工作排程器建立每日工作（關掉這個視窗也會照常簽到）
- 下方紀錄會即時顯示每次簽到的結果
"""
import json
import os
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, scrolledtext, ttk

FROZEN = getattr(sys, "frozen", False)  # 是否為打包後的 exe
BASE = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
CONFIG = BASE / "config.json"
LOG = BASE / "checkin.log"
SCRIPT = BASE / "checkin.py"
TASK_NAME = "來種水果吧每日簽到"
NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW


def checkin_command(windowless: bool) -> list:
    """回傳「執行一次簽到」的指令：exe 版用自己加 --run，原始碼版用 python checkin.py。"""
    if FROZEN:
        return [str(Path(sys.executable).resolve()), "--run"]
    exe = Path(sys.executable)
    name = "pythonw.exe" if windowless else "python.exe"
    cand = exe.with_name(name)
    return [str(cand if cand.exists() else exe), str(SCRIPT)]


def ps_quote(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def run_ps(script: str) -> subprocess.CompletedProcess:
    # 用 UTF-8 輸出，避免中文工作名稱亂碼
    full = "[Console]::OutputEncoding=[Text.Encoding]::UTF8;$ErrorActionPreference='Stop';" + script
    return subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", full],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        creationflags=NO_WINDOW,
    )


def split_ids(text: str) -> list:
    """逗號、頓號、分號、空格、換行都可以當分隔（與 checkin.py 的規則相同）。"""
    return list(dict.fromkeys(s for s in re.split(r"[,，、;；\s]+", text) if s))


def load_config():
    """回傳 (設定, 提醒文字)；設定檔壞掉時用預設值，讓視窗照樣能打開。"""
    default = {"ids": [], "time": "08:00", "headless": True}
    if not CONFIG.exists():
        return default, ""
    try:
        cfg = {**default, **json.loads(CONFIG.read_text(encoding="utf-8-sig"))}
        cfg["ids"] = split_ids(",".join(str(i) for i in cfg["ids"]))
    except (OSError, ValueError, TypeError):
        return default, "設定檔 config.json 格式有誤，請重新填 ID 與時間並儲存。\n"
    m = re.fullmatch(r"(\d{1,2}):(\d{1,2})", str(cfg["time"]).strip())
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        cfg["time"] = default["time"]
        return cfg, f"設定檔裡的時間格式有誤，先改用預設的 {default['time']}，請確認後重新儲存。\n"
    return cfg, ""


def save_config(cfg: dict) -> None:
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("來種水果吧！每日自動簽到")
        self.geometry("760x560")
        self.minsize(620, 420)
        self.cfg, config_warning = load_config()
        self.log_pos = 0
        self.running = False
        self.ui_q = queue.Queue()

        style = ttk.Style(self)
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass
        base_font = ("Microsoft JhengHei UI", 10)
        self.option_add("*Font", base_font)
        style.configure(".", font=base_font)

        top = ttk.Frame(self, padding=12)
        top.pack(fill="x")

        ttk.Label(top, text="遊戲 ID：").grid(row=0, column=0, sticky="w")
        self.id_var = tk.StringVar(value=", ".join(self.cfg.get("ids", [])))
        ttk.Entry(top, textvariable=self.id_var, width=40).grid(row=0, column=1, columnspan=4, sticky="we", pady=4)
        ttk.Label(top, text="多個 ID 用逗號或空格分隔", foreground="#777").grid(row=0, column=5, sticky="w", padx=6)

        ttk.Label(top, text="每天簽到時間：").grid(row=1, column=0, sticky="w")
        hh, mm = self.cfg["time"].split(":")
        self.hour = tk.StringVar(value=f"{int(hh):02d}")
        self.minute = tk.StringVar(value=f"{int(mm):02d}")
        ttk.Spinbox(top, from_=0, to=23, width=4, format="%02.0f", wrap=True,
                    textvariable=self.hour).grid(row=1, column=1, sticky="w", pady=4)
        ttk.Label(top, text="時").grid(row=1, column=2, sticky="w")
        ttk.Spinbox(top, from_=0, to=59, width=4, format="%02.0f", wrap=True,
                    textvariable=self.minute).grid(row=1, column=3, sticky="w")
        ttk.Label(top, text="分").grid(row=1, column=4, sticky="w")
        top.columnconfigure(5, weight=1)

        btns = ttk.Frame(self, padding=(12, 0))
        btns.pack(fill="x")
        ttk.Button(btns, text="儲存並設定排程", command=self.save_and_schedule).pack(side="left")
        self.run_btn = ttk.Button(btns, text="立即簽到", command=self.run_now)
        self.run_btn.pack(side="left", padx=8)
        ttk.Button(btns, text="取消排程", command=self.remove_schedule).pack(side="left")
        self.show_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(btns, text="立即簽到時顯示瀏覽器", variable=self.show_var).pack(side="left", padx=12)

        self.status = tk.StringVar(value="排程狀態：讀取中…")
        ttk.Label(self, textvariable=self.status, padding=(12, 8), foreground="#2563eb").pack(fill="x")

        log_head = ttk.Frame(self, padding=(12, 0))
        log_head.pack(fill="x")
        ttk.Label(log_head, text="簽到紀錄").pack(side="left")
        ttk.Button(log_head, text="清除畫面", command=self.clear_view).pack(side="right")
        ttk.Button(log_head, text="開啟紀錄檔", command=self.open_log).pack(side="right", padx=6)

        self.text = scrolledtext.ScrolledText(self, height=18, wrap="word", state="disabled",
                                              font=("Consolas", 10), background="#fbfbfb")
        self.text.pack(fill="both", expand=True, padx=12, pady=(4, 12))
        self.text.tag_configure("success", foreground="#15803d", font=("Microsoft JhengHei UI", 10, "bold"))
        self.text.tag_configure("already", foreground="#0e7490")
        self.text.tag_configure("fail", foreground="#dc2626", font=("Microsoft JhengHei UI", 10, "bold"))
        self.text.tag_configure("info", foreground="#555")

        self.load_log_initial()
        if config_warning:
            self.append(config_warning, "fail")
        self.after(2000, self.poll_log)
        self.after(200, self.pump_ui)
        threading.Thread(target=self.refresh_status, daemon=True).start()

    def pump_ui(self):
        """背景執行緒不能直接改畫面，改由主執行緒定時取出待辦。"""
        try:
            while True:
                func, args = self.ui_q.get_nowait()
                func(*args)
        except queue.Empty:
            pass
        self.after(200, self.pump_ui)

    # ---------- 設定 ----------
    def read_form(self):
        ids = split_ids(self.id_var.get())
        if not ids:
            messagebox.showwarning("缺少 ID", "請先輸入遊戲 ID")
            return None
        try:
            h, m = int(self.hour.get()), int(self.minute.get())
            assert 0 <= h <= 23 and 0 <= m <= 59
        except Exception:
            messagebox.showwarning("時間錯誤", "請輸入正確的時間（時 0–23，分 0–59）")
            return None
        self.cfg.update({"ids": ids, "time": f"{h:02d}:{m:02d}"})
        self.cfg.setdefault("headless", True)
        save_config(self.cfg)
        return self.cfg

    def save_and_schedule(self):
        cfg = self.read_form()
        if not cfg:
            return
        cmd = checkin_command(windowless=True)
        arg = " ".join(a if a.startswith("--") else f'"{a}"' for a in cmd[1:])
        script = (
            f"$a=New-ScheduledTaskAction -Execute {ps_quote(cmd[0])} "
            f"-Argument {ps_quote(arg)} -WorkingDirectory {ps_quote(str(BASE))};"
            f"$t=New-ScheduledTaskTrigger -Daily -At {ps_quote(cfg['time'])};"
            "$s=New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries "
            "-DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30);"
            f"Register-ScheduledTask -TaskName {ps_quote(TASK_NAME)} -Action $a -Trigger $t -Settings $s "
            "-Description '來種水果吧！官方支付中心 每日自動簽到' -Force | Out-Null"
        )
        r = run_ps(script)
        if r.returncode != 0:
            messagebox.showerror("設定排程失敗", r.stderr.strip() or r.stdout.strip())
            return
        self.append(f"已設定排程：每天 {cfg['time']} 幫 {', '.join(cfg['ids'])} 簽到\n", "info")
        threading.Thread(target=self.refresh_status, daemon=True).start()
        messagebox.showinfo("完成", f"已設定每天 {cfg['time']} 自動簽到。\n電腦需要開機並登入；錯過時間會在開機後補簽。")

    def remove_schedule(self):
        r = run_ps(f"Unregister-ScheduledTask -TaskName {ps_quote(TASK_NAME)} -Confirm:$false")
        if r.returncode != 0:
            messagebox.showinfo("取消排程", "目前沒有設定排程。")
        else:
            self.append("已取消每日排程\n", "info")
        threading.Thread(target=self.refresh_status, daemon=True).start()

    def refresh_status(self):
        r = run_ps(
            f"$i=Get-ScheduledTaskInfo -TaskName {ps_quote(TASK_NAME)};"
            "$n=if($i.NextRunTime){$i.NextRunTime.ToString('yyyy-MM-dd HH:mm')}else{'-'};"
            "$l=if($i.LastRunTime -and $i.LastRunTime.Year -gt 2000){$i.LastRunTime.ToString('yyyy-MM-dd HH:mm')}else{'尚未執行'};"
            "Write-Output \"$n|$l\""
        )
        if r.returncode != 0 or "|" not in r.stdout:
            msg = "排程狀態：尚未設定（按「儲存並設定排程」）"
        else:
            nxt, last = r.stdout.strip().split("|", 1)
            msg = f"排程狀態：已啟用　下次執行 {nxt}　上次執行 {last}"
        self.ui_q.put((self.status.set, (msg,)))

    # ---------- 立即簽到 ----------
    def run_now(self):
        if self.running or not self.read_form():
            return
        self.running = True
        self.run_btn.configure(state="disabled", text="簽到中…")
        args = checkin_command(windowless=False)
        if self.show_var.get():
            args.append("--show")

        def work():
            size_before = LOG.stat().st_size if LOG.exists() else 0
            env = dict(os.environ, PYTHONIOENCODING="utf-8")
            r = subprocess.run(args, cwd=str(BASE), env=env, creationflags=NO_WINDOW,
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            err = None
            size_after = LOG.stat().st_size if LOG.exists() else 0
            if r.returncode != 0 and size_after == size_before:  # 失敗卻沒留下紀錄＝程式本身沒跑起來
                tail = (r.stderr.strip() or r.stdout.strip()).splitlines()[-5:]
                err = "【簽到失敗】程式出錯：\n" + "\n".join(tail) + "\n"
            self.ui_q.put((self.run_done, (err,)))

        threading.Thread(target=work, daemon=True).start()

    def run_done(self, err=None):
        self.running = False
        self.run_btn.configure(state="normal", text="立即簽到")
        self.poll_log(reschedule=False)
        if err:
            self.append(err, "fail")

    # ---------- 紀錄 ----------
    @staticmethod
    def tag_for(line: str) -> str:
        if "【簽到成功】" in line:
            return "success"
        if "【今天已簽過】" in line:
            return "already"
        if "【簽到失敗】" in line or "【無法領取】" in line:
            return "fail"
        return "info"

    def append(self, text: str, tag: str):
        self.text.configure(state="normal")
        self.text.insert("end", text, tag)
        self.text.see("end")
        self.text.configure(state="disabled")

    def load_log_initial(self):
        if not LOG.exists():
            self.append("還沒有任何簽到紀錄。\n", "info")
            return
        data = LOG.read_bytes()
        self.log_pos = len(data)
        for line in data.decode("utf-8", "replace").splitlines()[-200:]:
            self.append(line + "\n", self.tag_for(line))

    def poll_log(self, reschedule=True):
        try:
            if LOG.exists():
                size = LOG.stat().st_size
                if size < self.log_pos:
                    self.log_pos = 0
                if size > self.log_pos:
                    with LOG.open("rb") as f:
                        f.seek(self.log_pos)
                        chunk = f.read()
                    self.log_pos += len(chunk)
                    for line in chunk.decode("utf-8", "replace").splitlines():
                        self.append(line + "\n", self.tag_for(line))
        finally:
            if reschedule:
                self.after(2000, self.poll_log)

    def clear_view(self):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")

    def open_log(self):
        if not LOG.exists():
            LOG.write_text("", encoding="utf-8")
        os.startfile(str(LOG))


if __name__ == "__main__":
    if "--run" in sys.argv:  # 排程或「立即簽到」呼叫：不開視窗，直接簽到
        import checkin
        sys.exit(checkin.main([a for a in sys.argv[1:] if a != "--run"]))
    App().mainloop()
