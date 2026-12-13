# 來種水果吧！官方支付中心 自動簽到

每天到 <https://pay-ap.riftskygames.com/mall-apmfo> 登錄遊戲 ID，並在「福利中心 → 簽到獎勵」按下領取。

## 雲端執行（GitHub Actions）

- 排程寫在 `.github/workflows/checkin.yml`，預設每天台灣時間 20:21（UTC 12:21）執行，GitHub 可能延遲數分鐘到數十分鐘。
- 遊戲 ID 放在 repo 的 **Settings → Secrets and variables → Actions** 裡的 `GAME_IDS`，多個 ID 用逗號分隔。
- 手動執行：**Actions → 每日簽到 → Run workflow**。
- 每次結果顯示在該次執行的摘要；簽到失敗時執行會變紅色，GitHub 會寄信通知。紀錄檔與出錯截圖在執行頁面下方的 Artifacts。
- 要改時間：修改 `cron` 那一行（注意是 UTC，台灣時間減 8 小時）。

## 本機執行（Windows）

- `FruitCheckin.exe`（不進版控）：圖形介面，可填 ID、設定時間與 Windows 排程。
- 原始碼：`checkin.py`（簽到）、`checkin_gui.pyw`（介面）。
- 重新打包：

```powershell
python -m PyInstaller --noconfirm --onefile --noconsole --name FruitCheckin --hidden-import checkin checkin_gui.pyw
```
