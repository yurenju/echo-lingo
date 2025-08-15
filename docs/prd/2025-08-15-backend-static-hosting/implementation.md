# 實作計畫

## PRD 參考

**PRD 文件路徑：** `docs/prd/2025-08-15-backend-static-hosting/prd.md`

> **重要提醒：** 實作過程中請經常參考 PRD 文件以了解：
>
> - 功能的商業目標和用戶價值
> - 完整的用戶故事和使用場景
> - 非功能性需求（性能、安全性等）
> - 系統架構和技術決策的背景脈絡

## 相關檔案

- `apps/backend/src/main.py` - Flask 主應用程式，需要修改以支援靜態檔案服務
- `apps/backend/static/index.html` - 需要建立的主要 HTML 頁面
- `apps/backend/static/css/app.css` - 需要建立的樣式檔案
- `apps/backend/static/js/app.js` - 需要建立的前端 JavaScript 邏輯
- `apps/backend/requirements.txt` - 可能需要更新 Flask-CORS 版本
- `acceptance.feature` - Gherkin 格式的驗收測試場景

## 任務

- [x] 1. 修改後端服務以支援靜態檔案託管
  - 1.1 更新 `main.py` 的 Flask 應用程式配置，設定 static_folder 路徑
  - 1.2 新增靜態檔案路由處理（'/' 和 '/<path:path>'）
  - 1.3 調整 CORS 設定，限制只允許本地來源（127.0.0.1:8000 和 localhost:8000）
  - 1.4 修改伺服器綁定地址從 "0.0.0.0" 改為 "127.0.0.1" 以確保本地限制
  - 1.5 調整 SSE endpoint 的資料格式，新增 type、timestamp 欄位

- [x] 2. 建立前端目錄結構和靜態檔案
  - 2.1 在 `apps/backend/` 下建立 `static` 目錄
  - 2.2 在 `static` 目錄下建立 `css` 和 `js` 子目錄
  - 2.3 建立 `static/index.html` 主頁面檔案
  - 2.4 建立 `static/css/app.css` 樣式檔案
  - 2.5 建立 `static/js/app.js` JavaScript 邏輯檔案

- [ ] 3. 實作前端 HTML 結構
  - 3.1 建立基本 HTML5 架構，設定語言為 zh-TW
  - 3.2 實作 header 區域，包含標題和連線狀態指示器
  - 3.3 實作控制區域，放置開始/停止切換按鈕
  - 3.4 實作翻譯顯示區域，分為原文和譯文兩個區塊
  - 3.5 正確引入 CSS 和 JavaScript 檔案路徑

- [ ] 4. 實作前端 JavaScript 邏輯
  - 4.1 建立 TranslationClient 類別來管理所有功能
  - 4.2 實作開始/停止按鈕的事件處理和切換邏輯
  - 4.3 實作 fetch API 呼叫後端的 /api/start 和 /api/stop
  - 4.4 實作 EventSource 連接 SSE endpoint 並處理訊息
  - 4.5 實作 UI 更新邏輯，根據狀態更新按鈕文字和狀態指示器
  - 4.6 實作翻譯結果顯示，更新原文和譯文區域的內容

- [ ] 5. 實作前端 CSS 樣式
  - 5.1 設定深色主題的基本樣式（背景色 #1a1a1a）
  - 5.2 實作響應式容器和版面配置（max-width: 1200px）
  - 5.3 設計狀態指示器樣式（連線中、未連線、錯誤三種狀態）
  - 5.4 設計按鈕樣式和 hover 效果
  - 5.5 設計翻譯區域的卡片樣式（背景色 #2a2a2a）
  - 5.6 設定合適的字體大小和行高以提升可讀性

- [ ] 6. 整合測試和除錯
  - 6.1 啟動後端服務並確認可以存取 http://127.0.0.1:8000
  - 6.2 測試靜態檔案服務是否正常（HTML、CSS、JS 都能正確載入）
  - 6.3 測試開始/停止功能是否能正確呼叫 API
  - 6.4 測試 SSE 連線是否建立並能接收翻譯結果
  - 6.5 測試從外部 IP 存取是否被正確拒絕
  - 6.6 修復發現的任何問題和錯誤

- [ ] 7. 執行驗收測試
  - 7.1 使用 AI 讀取 acceptance.feature 檔案
  - 7.2 透過指令或 MCP 瀏覽器操作執行每個場景
  - 7.3 驗證所有場景通過並記錄結果