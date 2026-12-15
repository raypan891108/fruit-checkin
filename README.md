# 來種水果吧！官方支付中心 自動簽到

每天自動到 <https://pay-ap.riftskygames.com/mall-apmfo> 登錄你的遊戲 ID，並在「福利中心 → 簽到獎勵」按下領取。
在 GitHub 雲端執行：**電腦不用開機、免費、不需要遊戲密碼**（這個網站只要遊戲 ID）。

> [!IMPORTANT]
> ### 🔒 你的遊戲 ID 不會被別人看到
> - **加密保存**：ID 存在 GitHub 加密的 **Secrets** 裡，設定後任何人都讀不到，連你自己也只能更新、看不到內容。
> - **紀錄自動遮蔽**：每天的執行紀錄中，ID 都會自動顯示成 `***`。角色名稱會顯示出來，方便確認是哪個帳號簽到成功；不想公開角色名稱的話，複製時把 repo 設成 **Private** 就好。
> - **各用各的**：用範本複製後是你自己獨立的 repo，原作者和其他人都看不到你的設定。
> - **程式碼裡沒有任何 ID**：本專案的程式碼和說明都不包含任何人的 ID。

---

## 📖 使用教學（第一次大約 5 分鐘，建議用電腦操作）

### 步驟 0：準備 GitHub 帳號
還沒有帳號的話，到 <https://github.com/signup> 免費註冊一個，註冊完記得登入。

### 步驟 1：複製一份到你自己的帳號
1. 在這個頁面右上方，找到綠色按鈕 **Use this template**，點它。
2. 選 **Create a new repository**。
3. 在新頁面裡：
   - **Repository name**：隨便取，例如 `fruit-checkin`
   - 選 **Private**（只有你看得到）
   - 其他都不用動
4. 按最下面綠色的 **Create repository**。

完成後你會在「自己的」repo 頁面（網址是 `github.com/你的帳號/fruit-checkin`），接下來的步驟都在這裡做。

### 步驟 2：填入你的遊戲 ID
1. 點上方分頁的 **Settings**（齒輪圖示，在最右邊）。
2. 左邊選單往下找 **Secrets and variables**，點開後選 **Actions**。
3. 按綠色的 **New repository secret**。
4. 填寫：
   - **Name**：`GAME_IDS`（請照抄，全大寫）
   - **Secret**：你的遊戲 ID，例如 `12345678`
     （有多個帳號就用逗號隔開：`12345678,87654321`）
5. 按 **Add secret**。

> 不知道遊戲 ID？在遊戲裡點自己的頭像打開 **個人資訊**，上面「ID」那一欄就是。
> （[儲值中心網站](https://pay-ap.riftskygames.com/mall-apmfo) 輸入框旁邊的 **?** 也有示意圖。）

### 步驟 3：手動跑一次，確認成功
1. 點上方分頁的 **Actions**（播放鍵圖示）。
   - 如果看到「I understand my workflows, go ahead and enable them」，先按它。
2. 左邊點 **每日簽到**。
3. 右邊按 **Run workflow** → 再按綠色的 **Run workflow**。
4. 等 1～2 分鐘後重新整理頁面，最上面出現 ✅ 綠勾就成功了。
5. 點進那一筆可以看到結果：
   - 【簽到成功】→ 今天的獎勵領好了
   - 【今天已簽過】→ 你今天已經手動領過，也代表設定正確
   - 【簽到失敗】→ 通常是 ID 打錯，回步驟 2 修改 `GAME_IDS`（點它旁邊的鉛筆圖示）

**完成！之後每天中午 12 點左右會自動簽到（下午 1:25～2:00 還有備用時間），不用再做任何事。**

---

## ❓ 常見問題

- **幾點簽到？** 預設每天台灣時間中午 12:00，另外在下午 1:25～2:00 每 5 分鐘有一次備用簽到。GitHub 可能延遲或跳過其中幾次，只要有一次成功就會領到；已經簽過的話會顯示【今天已簽過】，不會重複領。
  想改時間：在你的 repo 打開 `.github/workflows/checkin.yml`，按鉛筆圖示編輯 `cron` 那幾行（第一行是中午，後兩行是備用時間）。它是 UTC 時間（台灣時間減 8 小時），例如早上 8:00 寫 `"0 0 * * *"`、中午 12:30 寫 `"30 4 * * *"`，改完按 **Commit changes**。
- **怎麼知道每天有沒有成功？** 到 **Actions** 頁面看。失敗時那一筆會變紅色 ❌，GitHub 也會寄信通知你。
- **ID 會被別人看到嗎？** 不會。ID 存在加密的 Secret 裡，執行紀錄中的 ID 會自動遮成 `***`，只會顯示角色名稱（詳見最上方「🔒 你的遊戲 ID 不會被別人看到」）。
- **要錢嗎？** 不用。每次執行約 1～2 分鐘，一天最多 9 次，仍低於 GitHub 每月的免費額度。
- **會不會過一陣子就自己停了？** 不會，每次執行都會自動保持排程啟用。
- **可以用手機設定嗎？** 可以但不好找按鈕，建議用電腦；手機瀏覽器可切換成「電腦版網站」。

---

## 本機執行（Windows，選用）

- `checkin.py`：簽到程式；`checkin_gui.pyw`：圖形介面，可填 ID、設定時間與 Windows 排程。
- 需要 Python 3 與 `pip install -r requirements.txt`。
- 打包成 exe：

```powershell
python -m PyInstaller --noconfirm --onefile --noconsole --name FruitCheckin --hidden-import checkin checkin_gui.pyw
```
