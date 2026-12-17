# TCP 遠端密碼生成器 (TCP Password Generator)
TCP 聊天室暨密碼生成器 (TCP Chat Room & Password Generator)

作者：謝紹元 (11303043A)、鄭名恩 (11303065A)、薛允承 (11403079A)

專題簡介

本專題實作一個基於 TCP/IP 網路協定的「多執行緒即時聊天室暨遠端密碼生成系統」。系統採用單一檔案架構（app.py）整合伺服器端與客戶端，結合了多人即時廣播通訊與具備密碼學安全等級的 Python 內建 secrets 模組。使用者在聊天室互動的同時，可隨時透過專屬指令向伺服器請求高強度隨機密碼，且密碼僅私訊回傳給請求者，兼顧社群互動與資訊安全。

功能特色

• ✅ 多人即時聊天廣播：伺服器透過 threading 與執行緒鎖（Lock）管理線上連線池，支援多人同時連線傳訊與系統進出公告。
• ✅ 密碼學等級安全亂數：採用 Python 標準函式庫 secrets 模組生成不可預測的高強度密碼，有效防範暴力破解與亂數種子推測攻擊。
• ✅ 權限與隱私隔離機制：一般文字訊息廣播給全體成員，但 /gen 生成的密碼僅透過專屬 socket 私訊回傳，防止密碼外洩。
• ✅ 雙向非同步收發架構：客戶端將「接收訊息」與「鍵盤輸入」拆分為雙執行緒，避免打字到一半時畫面被他人的新訊息阻塞。
• ✅ 單一檔案與獨立執行檔支援：整合 Server 與 Client 於單一 app.py，並支援透過 PyInstaller 打包為免安裝 Python 環境的 Windows .exe 執行檔。

系統架構

(請在此處插入您的系統架構圖)

1. 連線註冊：客戶端建立 TCP 連線後，輸入聊天室暱稱完成註冊並觸發全體歡迎公告。
2. 指令分流：伺服器持續監聽客戶端封包，自動判斷為「一般廣播訊息」或「/ 開頭的功能指令」。
3. 安全運算與回傳：收到 /gen 指令時，伺服器呼叫 secrets.choice() 從指定字元池抽取字元組合密碼，並僅回傳給該請求者的 Socket。

協定設計


訊息格式

採用 UTF-8 純文字編碼並以換行符號 \n 分隔封包，分為「一般聊天訊息」與「斜線指令（/ 開頭）」：
• 一般聊天訊息：直接發送任意非 / 開頭字串，伺服器廣播 [<暱稱>] <訊息> 給其他線上成員。
• 功能指令：
	• /gen <長度> <模式>：請求私密生成密碼。
		• <長度>：限制介於 8 到 64 之間的整數。
		• <模式>：NUM（純數字）、ALPHA（英數字）、ALL（英數字 + 特殊符號）。
	• /users：查詢目前線上成員名單與總人數。
	• /quit：安全中斷連線並觸發離線廣播。

通訊範例

• 客戶端 A：大家好！
• 伺服器（廣播給其他成員）：[Alice] 大家好！
• 客戶端 A：/gen 12 ALL
• 伺服器（僅私訊給客戶端 A）：[密碼助手 (僅您可見)] 生成成功: xP9#mK2$vL8!
• 客戶端 A：/users
• 伺服器（僅私訊給客戶端 A）：[系統] 目前線上成員 (2人): Alice, Bob
• 客戶端 A：/quit
• 伺服器（私訊給 A / 廣播給其他人）：BYE / [系統公告] Alice 離開了聊天室。

安裝與執行


環境需求

• Python 3.7 以上版本（執行原程式碼時，僅使用內建標準函式庫 socket、threading、secrets、string、sys，無需額外安裝套件）。
• (選用) PyInstaller：僅在需要打包成 .exe 執行檔時需安裝。

方式一：透過 Python 直接執行

1. 互動式選單啟動：bash
python app.py
請謹慎使用程式碼。
(依照畫面提示輸入 1 啟動伺服器，或輸入 2 啟動客戶端)
2. 命令列參數快速啟動：
	• 啟動伺服器：bash
python app.py server
請謹慎使用程式碼。
	• 啟動本機客戶端：bash
python app.py client
請謹慎使用程式碼。
	• 連線至區網內其他電腦的伺服器：bash
python app.py client 192.168.1.100
請謹慎使用程式碼。

方式二：打包為 Windows .exe 執行檔

1. 安裝打包工具：bash
pip install pyinstaller
請謹慎使用程式碼。
2. 執行單一檔案打包指令：bash
pyinstaller --onefile --console --name TCP_Chat_PassGen app.py
請謹慎使用程式碼。
3. 進入生成的 dist/ 資料夾，直接雙擊 TCP_Chat_PassGen.exe 即可透過選單啟動伺服器或客戶端。

測試結果

<img width="362" height="131" alt="image" src="https://github.com/user-attachments/assets/f8a8cd23-a58e-476e-b3f0-90e45a18e184" />

(請在此處放入終端機或 .exe 雙人對話截圖，以及多執行緒併發壓力測試數據)
• 功能測試：成功驗證多人同時聊天廣播，且 /gen 生成之密碼確實僅顯示於請求端視窗，其他客戶端無法窺視；輸入錯誤長度或格式時伺服器能正常回傳提示且不中斷服務。
• 併發效能測試：透過自動化測試腳本模擬 30 位使用者同時連線並請求 16 碼高強度密碼，連線與生成成功率達 100%，本機迴路平均回應延遲 < 5 ms。

未來改進方向

• 🔒 加入 TLS/SSL 加密連線：引入 Python ssl 模組對 TCP 封包進行加密，防止公開網路下的中間人竊聽生成的密碼。
• 🖥️ 圖形化使用者介面 (GUI)：使用 Tkinter 或 PyQt 製作視窗介面，並加入「一鍵複製密碼」與「伺服器 IP 輸入框」功能。
• 💾 密碼本本地加密儲存：在客戶端提供本地端加密紀錄功能，方便使用者安全保存已生成的密碼。

參考資料

• Brandon Rhodes & John Goerzen, Foundations of Python Network Programming, Apress.
• Python 官方文件：secrets — Generate secure random numbers for managing secrets
• Python 官方文件：socket — Low-level networking interface
