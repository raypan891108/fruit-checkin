"""來種水果吧！官方支付中心 每日簽到（福利中心 → 簽到獎勵 → 領取）

用法：
    python checkin.py            # 依 config.json 執行（預設無頭模式）
    python checkin.py --show     # 顯示瀏覽器視窗，方便除錯
"""
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

if getattr(sys, "frozen", False):  # 打包成 exe 時，設定與紀錄放在 exe 旁邊
    BASE = Path(sys.executable).resolve().parent
else:
    BASE = Path(__file__).resolve().parent
CONFIG = BASE / "config.json"
LOG = BASE / "checkin.log"
SHOTS = BASE / "screenshots"
URL = "https://pay-ap.riftskygames.com/mall-apmfo"
LABELS = {
    "success": "【簽到成功】",
    "already": "【今天已簽過】",
    "unavailable": "【無法領取】",
    "fail": "【簽到失敗】",
}


class BadId(Exception):
    """ID 錯誤：重試也沒用。"""


class ConfigError(Exception):
    """設定有問題（沒填 ID、設定檔壞掉）。"""


class NoBrowser(Exception):
    """電腦上沒有可用的瀏覽器。"""


IN_ACTIONS = bool(os.environ.get("GITHUB_ACTIONS"))  # 是否在 GitHub Actions（公開紀錄）上執行
_HIDDEN: list = []


def hide(value) -> None:
    """在 GitHub Actions 上把遊戲 ID 從所有紀錄中遮成 ***（角色名稱會顯示，方便確認是哪個帳號）。"""
    value = str(value).strip()
    if IN_ACTIONS and value and value not in _HIDDEN:
        _HIDDEN.append(value)
        _HIDDEN.sort(key=len, reverse=True)
        if sys.stdout:
            print(f"::add-mask::{value}", flush=True)


def log(msg: str) -> None:
    for secret in _HIDDEN:
        msg = msg.replace(secret, "***")
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    if sys.stdout:  # 用 pythonw（排程）執行時沒有 stdout
        try:
            print(line, flush=True)
        except Exception:
            pass
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary and msg.startswith("【"):  # 在 GitHub Actions 的執行摘要顯示結果
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"- {line}\n")


def close_popups(page) -> None:
    """關掉進站時自動跳出的「儲值指南」等對話框。"""
    for _ in range(3):
        closes = page.locator(".dialog-close:visible, .viewer-close:visible")
        if closes.count() == 0:
            return
        try:
            closes.first.click(timeout=2000)
            page.wait_for_timeout(500)
        except PWTimeout:
            return


def checkin_one(browser, game_id: str) -> str:
    ctx = browser.new_context(locale="zh-TW", viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    try:
        page.goto(URL, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(1500)
        close_popups(page)

        # 0. 強制切成繁體中文（雲端主機在美國，網站可能預設顯示英文，而下面靠中文字判斷）
        lang = page.locator("select:has(option[value='tw'])").first
        if lang.count() and lang.input_value() != "tw":
            lang.select_option("tw")
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(1500)
            close_popups(page)

        # 1. 輸入 ID 並登錄
        page.locator(".login-input-wrapper input, input[placeholder*='ID']").first.fill(game_id)
        page.locator(".login-btn").first.click()

        # 2. 若跳出角色/伺服器選擇，直接按確認（使用預設角色）
        role_ok = page.locator(".dialog-inner--role .submit-pay-btn")
        logged_in = page.locator(".login--login")
        not_found = page.get_by_text("沒有找到您的角色")
        deadline = time.time() + 30
        while time.time() < deadline:
            if logged_in.is_visible():
                break
            if not_found.first.is_visible():
                raise BadId(f"網站找不到這個 ID 的角色，請確認 ID「{game_id}」是否正確")
            if role_ok.is_visible():
                role_ok.click()
            page.wait_for_timeout(500)
        if not logged_in.is_visible():
            raise RuntimeError("登錄失敗（30 秒內未看到已登入狀態），請確認 ID 是否正確")
        role = page.locator(".login--login .user-name .name").first.inner_text().strip()
        page.wait_for_timeout(1500)
        close_popups(page)

        # 3. 打開福利中心 → 簽到獎勵分頁
        page.locator(".gift-box-wrap").first.click()
        tab = page.locator(".trigger-item", has_text="簽到")
        tab.first.wait_for(state="visible", timeout=10000)
        tab.first.click()
        page.wait_for_timeout(800)

        # 4. 按下「領取」
        dialog = tab.first.locator("xpath=ancestor::*[contains(@class,'dialog-body')][1]")
        btn = dialog.locator(".submit-pay-btn").first
        btn.wait_for(state="visible", timeout=10000)
        text = btn.inner_text().strip()
        cls = btn.get_attribute("class") or ""

        if "已領取" in text:
            return "already", f"角色「{role}」今天已經簽到過了"
        if "disabled" in cls:
            return "unavailable", f"角色「{role}」目前無法領取（按鈕顯示「{text}」）"

        btn.click()
        toast = page.locator(".van-toast:visible").first
        try:
            toast.wait_for(state="visible", timeout=10000)
            toast_text = toast.inner_text().strip()
        except PWTimeout:
            toast_text = ""
        page.wait_for_timeout(1500)
        after = btn.inner_text().strip()
        detail = f"網站回應「{toast_text or '無'}」，按鈕顯示「{after}」"
        if "失敗" in toast_text:
            raise RuntimeError(f"角色「{role}」領取失敗：{detail}")
        if "成功" in toast_text or "已領取" in after:
            return "success", f"角色「{role}」簽到成功：{detail}"
        raise RuntimeError(f"角色「{role}」無法確認是否成功：{detail}")
    except BadId:
        raise
    except Exception:
        if IN_ACTIONS:  # 截圖會拍到 ID 與角色名稱，公開的雲端紀錄不保存
            raise
        SHOTS.mkdir(exist_ok=True)
        shot = SHOTS / f"error_{datetime.now():%Y%m%d_%H%M%S}.png"
        page.screenshot(path=str(shot), full_page=True)
        log(f"出錯時的畫面已存到 {shot}")
        raise
    finally:
        ctx.close()


def launch_browser(p, headless: bool):
    """優先用電腦內建的 Edge / Chrome，這樣 exe 不必附帶 300MB 的瀏覽器。"""
    errors = []
    for channel in ("msedge", "chrome", None):
        try:
            if channel:
                return p.chromium.launch(channel=channel, headless=headless)
            return p.chromium.launch(headless=headless)
        except Exception as e:
            errors.append(f"{channel or 'chromium'}: {str(e).strip().splitlines()[0]}")
    raise NoBrowser("找不到可用的瀏覽器（Edge / Chrome）：" + "；".join(errors))


def split_ids(text: str) -> list:
    """把一串 ID 拆開：逗號、頓號、分號、空格、換行都可以當分隔，重複的只留一個。"""
    return list(dict.fromkeys(s for s in re.split(r"[,，、;；\s]+", text) if s))


def load_settings():
    """回傳 (ID 清單, 是否無頭模式)；設定有問題時丟出 ConfigError。"""
    env_ids = os.environ.get("GAME_IDS", "")
    if env_ids.strip():  # 雲端（GitHub Actions）用環境變數提供 ID
        ids, headless = split_ids(env_ids), True
    elif IN_ACTIONS:
        raise ConfigError("還沒有設定遊戲 ID：請到 Settings → Secrets and variables → Actions，新增名稱為 GAME_IDS 的 secret")
    elif not CONFIG.exists():
        raise ConfigError(f"找不到設定檔 {CONFIG.name}，請先在視窗裡填 ID 並儲存")
    else:
        try:
            cfg = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
            ids = split_ids(",".join(str(i) for i in cfg.get("ids", [])))
            headless = bool(cfg.get("headless", True))
        except (OSError, ValueError, AttributeError, TypeError) as e:
            raise ConfigError(f"設定檔 {CONFIG.name} 格式有誤，請在視窗裡重新填 ID 並儲存（{type(e).__name__}）") from e
    if not ids:
        raise ConfigError("設定裡沒有任何 ID，請先填入遊戲 ID")
    return ids, headless


def close_quietly(browser) -> None:
    try:
        if browser:
            browser.close()
    except Exception:
        pass


def run(argv) -> int:
    try:
        ids, headless = load_settings()
    except ConfigError as e:
        log(f"{LABELS['fail']} {e}")
        return 2
    for gid in ids:
        hide(gid)
    headless = headless and "--show" not in argv

    failed = 0
    with sync_playwright() as p:
        browser = None
        for gid in ids:
            for attempt in range(1, 4):
                try:
                    if browser is None or not browser.is_connected():  # 瀏覽器當掉時重開一個，重試才有用
                        close_quietly(browser)
                        browser = launch_browser(p, headless)
                    log(f"ID {gid} 開始簽到（第 {attempt} 次嘗試）")
                    kind, msg = checkin_one(browser, gid)
                    log(f"{LABELS[kind]} ID {gid}：{msg}")
                    if kind == "unavailable":
                        failed += 1
                    break
                except BadId as e:
                    log(f"{LABELS['fail']} ID {gid}：{e}")
                    failed += 1
                    break
                except NoBrowser as e:
                    log(f"{LABELS['fail']} {e}")
                    return 3
                except Exception as e:
                    first_line = str(e).strip().splitlines()[0] if str(e).strip() else type(e).__name__
                    if attempt == 3:
                        log(f"{LABELS['fail']} ID {gid}：{first_line}")
                        failed += 1
                    else:
                        log(f"ID {gid} 這次沒成功，10 秒後重試：{first_line}")
                        time.sleep(10)
        close_quietly(browser)
    return 1 if failed else 0


def main(argv=None) -> int:
    try:
        return run(sys.argv[1:] if argv is None else argv)
    except Exception as e:  # 排程執行時沒有視窗，任何意外都要留下紀錄
        log(f"{LABELS['fail']} 程式發生意外：{type(e).__name__}：{(str(e).strip().splitlines() or [''])[0]}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
