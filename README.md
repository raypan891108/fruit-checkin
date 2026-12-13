# 來種水果吧！官方支付中心 自動簽到

每天自動到 <https://pay-ap.riftskygames.com/mall-apmfo> 登錄你的遊戲 ID，並在「福利中心 → 簽到獎勵」按下領取。
在 GitHub 雲端執行，電腦不用開機，也不需要密碼（這個網站只要遊戲 ID）。

## 給朋友：3 步驟開始用

1. 按右上角綠色的 **Use this template → Create a new repository**，複製一份到你自己的帳號（建議選 **Private**）。
2. 在你的新 repo 進入 **Settings → Secrets and variables → Actions → New repository secret**：
   - Name：`GAME_IDS`
   - Secret：你的遊戲 ID（多個帳號用逗號分隔，例如 `12345678,87654321`）
3. 進入 **Actions → 每日簽到 → Run workflow** 手動跑一次。看到綠勾、摘要寫【簽到成功】或【今天已簽過】就完成了，之後每天會自動簽到。

## 常見問題

- **幾點簽到？** 預設每天台灣時間 20:21。要改時間就編輯 `.github/workflows/checkin.yml` 裡的 `cron`，那是 UTC 時間（台灣時間減 8 小時），例如早上 8:00 寫 `"0 0 * * *"`。GitHub 排程可能延遲幾分鐘到數十分鐘。
- **怎麼知道有沒有成功？** 到 **Actions** 頁面看。簽到失敗時那次執行會變紅色，GitHub 會寄信通知你。
- **ID 會被別人看到嗎？** 不會。ID 存在加密的 Secret 裡，執行紀錄中的 ID 和角色名稱都會自動遮成 `***`。
- **會不會過一陣子就停了？** 不會。每次執行都會自動保持排程啟用，避免 GitHub 對 60 天沒更新的 repo 停用排程。

## 本機執行（Windows，選用）

- `checkin.py`：簽到程式；`checkin_gui.pyw`：圖形介面，可填 ID、設定時間與 Windows 排程。
- 需要 Python 3 與 `pip install -r requirements.txt`。
- 打包成 exe：

```powershell
python -m PyInstaller --noconfirm --onefile --noconsole --name FruitCheckin --hidden-import checkin checkin_gui.pyw
```
