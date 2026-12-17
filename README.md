# TCP 安全聊天室暨遠端密碼生成器 (TLS Secure Chat & Password Generator)

**作者**：謝紹元 (11303043A)、鄭名恩 (11303065A)、薛允承 (11403079A)

## 專題簡介
本專題實作一個基於 TCP/IP 與 **TLS/SSL 加密協定** 的「全圖形化多執行緒安全聊天室暨遠端密碼生成系統」。系統採用單一檔案架構（`app_gui.py`）整合啟動器選單、伺服器監控儀表板（Server GUI）與客戶端操作視窗（Client GUI），並結合具備密碼學安全等級的 Python 內建 `secrets` 模組與本地 AES 加密密碼本。使用者不僅能在加密通道中進行多人即時通訊，還能隨時向伺服器請求高強度隨機密碼、一鍵複製，並透過主密碼加密儲存於本地端，從「傳輸層」到「儲存層」提供全方位的資訊安全防護。

## 功能特色
* ✅ **TLS/SSL 端對端加密連線**：導入 Python `ssl` 模組與自動 RSA-2048 自簽憑證生成機制（`server.crt` / `server.key`），將明文 TCP 升級為 `SSLSocket`，徹底防範公開網路下的中間人攻擊（MITM）與封包竊聽。
* ✅ **全圖形化使用者介面 (Server & Client GUI)**：
  * **伺服器監控台**：自動偵測並顯示本機區網 IP、即時線上成員名單、協商之 TLS 加密協定版本，以及零密碼明文之安全事件日誌。
  * **客戶端視窗**：內建「伺服器 IP 輸入框」、即時聊天捲動視窗、密碼長度與字元模式選單，以及專屬「**📋 一鍵複製密碼**」按鈕。
* ✅ **本地 AES 加密密碼本 (`vault.dat`)**：透過 `PBKDF2HMAC`（100,000 次 SHA-256 迭代）將使用者的「主密碼」衍生為對稱金鑰，並以 `Fernet`（AES-128-CBC + HMAC-SHA256 驗證）加密保存歷史密碼與用途備註。
* ✅ **密碼學等級安全亂數**：伺服器端採用 `secrets.choice()` 生成不可預測的高強度密碼，且透過專屬協定前綴（`PWD_RESULT:`）僅私訊回傳給請求者，不廣播給聊天室其他成員。
* ✅ **無黑框獨立執行檔支援**：全系統皆為 Tkinter 圖形介面，支援透過 `PyInstaller` 搭配 `--noconsole` 參數打包為純視窗化的 Windows `.exe` 執行檔。

## 系統架構
*(請在此處插入您的系統架構圖)*

```text
+-----------------------------------+   1. TLS 握手 (RSA-2048 憑證驗證)   +-----------------------------------+
|        客戶端 (Tkinter GUI)        | <=================================> |       伺服器監控台 (Server GUI)     |
|                                   |                                     |                                   |
|  - IP 輸入框 / 即時聊天視窗        |   2. 一般訊息 (全體加密廣播)         |  - 區網 IP 顯示 / TLS 協定監控     |
|  - 一鍵複製密碼按鈕                | <---------------------------------> |  - 多執行緒連線管理池 (Lock)       |
|  - 本地加密密碼本 (vault.dat)      |   3. /GEN 16 ALL -> PWD_RESULT      |  - secrets 密碼學亂數引擎         |
+-----------------------------------+ <---------------------------------> +-----------------------------------+
                 |                                    (僅私訊回傳請求者)
                 v
   [PBKDF2 + AES/Fernet 本地加密儲存]
```

### 安全流程運作說明
1. **憑證初始化與 TLS 握手**：伺服器監控台啟動時自動檢查並生成 RSA-2048 自簽憑證；客戶端連線時透過 `ssl.SSLContext` 建立加密通道，確保後續所有聊天與密碼封包皆以密文傳輸。
2. **指令分流與隱私隔離**：伺服器收到一般文字時廣播給所有連線；收到 `/GEN` 指令時呼叫 `secrets` 模組運算，並加上 `PWD_RESULT:` 標記僅回傳給請求者，客戶端 GUI 收到後自動填入密碼顯示框。
3. **本地密碼本加解密**：使用者點擊「💾 加密存入密碼本」或「🔐 開啟密碼本」時，需輸入「主密碼」透過 PBKDF2 衍生金鑰解密 `vault.dat`，確保即使電腦檔案遭竊，密碼紀錄仍受 AES 加密保護。

## 協定設計

### 訊息格式
所有封包皆經過 TLS 加密通道傳輸，內部採用 UTF-8 編碼並以換行符號 `\n` 分隔：
* **連線註冊**：TLS 握手完成後，客戶端發送 `<暱稱>` 完成註冊並觸發全體歡迎公告。
* **一般聊天訊息**：客戶端發送非 `/` 開頭字串，伺服器廣播 `[<暱稱>] <訊息>` 給其他成員。
* **功能指令（客戶端 -> 伺服器）**：
  * `/GEN <長度> <模式>`：請求私密生成密碼（長度限 `8~64`，模式支援 `NUM`、`ALPHA`、`ALL`）。
  * `/USERS`：查詢目前線上成員名單與總人數。
  * `/QUIT`：安全中斷連線並觸發離線廣播。
* **專屬回應前綴（伺服器 -> 客戶端）**：
  * `PWD_RESULT:<生成的密碼>`：觸發客戶端 GUI 自動將密碼填入「生成結果」欄位，不顯示於公開聊天區。

### 通訊範例
* **客戶端 A（聊天）**：`大家好！` -> **伺服器廣播**：`[Alice] 大家好！`
* **客戶端 A（生成密碼）**：`/gen 16 ALL`
* **伺服器（僅私訊給 A）**：`PWD_RESULT:k9#Lm2$vP8!xQ4@z` -> **客戶端 A GUI**：自動填入密碼框並提示 `[密碼助手] 🔒 已透過 TLS 加密通道接收新密碼！`

## 安裝與執行

### 環境需求
* Python 3.7 以上版本（GUI 使用內建 `tkinter`，網路與亂數使用內建 `socket`、`ssl`、`secrets`、`threading`）。
* **外部加密套件**：`cryptography`（用於生成 TLS 自簽憑證與 AES 本地密碼本）。

### 安裝步驟
1. 安裝加密依賴套件：
   ```bash
   pip install cryptography
   ```
2. *(選用)* 若需打包為 Windows 獨立 `.exe` 執行檔，請安裝 `PyInstaller`：
   ```bash
   pip install pyinstaller
   ```

### 執行方式
* **方式一：透過 Python 啟動圖形選單**
  ```bash
  python app_gui.py
  ```
  *(執行後會跳出啟動模式視窗，可選擇「1. 啟動伺服器監控台 (Server GUI)」或「2. 啟動客戶端視窗 (Client GUI)」；亦可使用指令參數 `python app_gui.py server` 或 `python app_gui.py client` 快速啟動)*

* **方式二：打包為無黑框 Windows `.exe` 執行檔**
  ```bash
  pyinstaller --onefile --noconsole --clean --name TCP_Secure_PassGen app_gui.py
  ```
  打包完成後，進入 `dist/` 資料夾並雙擊 `TCP_Secure_PassGen.exe` 即可開啟純圖形化啟動選單。

## 測試結果
1. **【TLS伺服器監控台（Server GUI）】**

<img width="683" height="529" alt="image" src="https://github.com/user-attachments/assets/a55dfe03-ccd7-447c-8aa3-ca1053d2fb47" />

2. **【Tkinter客戶端GUI連線與即時聊天】**

<img width="682" height="592" alt="image" src="https://github.com/user-attachments/assets/ec7a70c3-c8c7-4261-a144-d77f22047c48" />

3. **【遠端密碼生成與一鍵複製功能跟加密功能】**
   
 <img width="1920" height="1080" alt="image" src="https://github.com/user-attachments/assets/a513142a-bb7d-4b01-b296-591124c53492" />

5. **【AES 本地加密密碼本 (`vault.dat`)】**
   
<img width="1361" height="767" alt="image" src="https://github.com/user-attachments/assets/4b3810ce-69a4-44cf-9a02-292be24c66d8" />

6. **【壓力測試統計圖】**

<img width="362" height="131" alt="image" src="https://github.com/user-attachments/assets/ddd54130-259a-4ee6-9fbd-f3f7ce10c455" />

7. **【生成的密碼強度測試,使用passcheckr測試】**

<img width="341" height="284" alt="image" src="https://github.com/user-attachments/assets/f5253b9d-f15c-4c6b-b26b-81b99b1cd32c" />

### 安全與效能測試數據
* **封包竊聽測試（Wireshark 抓包驗證）**：開啟 TLS 加密後，擷取本機或區網傳輸封包皆顯示為 `TLSv1.3 Application Data` 加密亂碼，成功防止明文密碼外洩。
* **本機儲存安全測試**：無主密碼或輸入錯誤主密碼時，系統觸發 `InvalidToken` 例外並拒絕解密，確保本地密碼本安全性。

## 未來改進方向
* 🔑 **正式 CA 憑證與雙向認證 (mTLS)**：支援匯入 Let's Encrypt 等正式 SSL 憑證，並加入客戶端憑證驗證機制，取代自簽憑證的 `CERT_NONE` 驗證模式。
* ⏱️ **剪貼簿自動清除與密碼過期提醒**：在點擊「一鍵複製密碼」後加入倒數計時器（例如 30 秒後自動清空系統剪貼簿），進一步提升日常使用安全性。
* 📤 **密碼本匯出與備份功能**：支援將加密密碼本匯出為受密碼保護的 CSV 或 JSON 備份檔，方便跨裝置遷移。

## 參考資料
* Brandon Rhodes & John Goerzen, *Foundations of Python Network Programming*, Apress.
* Python 官方文件：[ssl — TLS/SSL wrapper for socket objects](https://docs.python.org/3/library/ssl.html)
* Python 官方文件：[secrets — Generate secure random numbers for managing secrets](https://docs.python.org/3/library/secrets.html)
* Python Cryptography Authority (PyCA)：[cryptography — Fernet & X.509 Documentation](https://cryptography.io/)
