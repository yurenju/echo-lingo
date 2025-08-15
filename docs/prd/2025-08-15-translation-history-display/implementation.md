# 實作計畫

## PRD 參考

**PRD 文件路徑：** `docs/prd/2025-08-15-translation-history-display/prd.md`

> **重要提醒：** 實作過程中請經常參考 PRD 文件以了解：
>
> - 功能的商業目標和用戶價值：提供翻譝對話脈絡，提升使用者體驗
> - 完整的用戶故事和使用場景：查看歷史、觀察改善過程、區分信心度
> - 非功能性需求：維持現有設計一致性，無需自動滾動和清除功能
> - 系統架構和技術決策的背景脈絡：前端狀態管理、SSE 整合、DOM 操作

## 相關檔案

- `apps/backend/static/index.html` - 需要修改 HTML 結構以支援歷史列表顯示
- `apps/backend/static/js/app.js` - 需要重構 displayTranslation 邏輯和新增歷史管理功能
- `apps/backend/static/css/app.css` - 需要新增歷史列表樣式和信心度視覺區分
- `apps/backend/src/main.py` - 後端 SSE API（無需修改，已支援 replaces 欄位）
- `apps/backend/src/segment_tracker.py` - 後端句子追蹤邏輯（無需修改，已有完整支援）
- `acceptance.feature` - Gherkin 格式的驗收測試場景

## 任務

- [x] 1. 重構 HTML 結構以支援翻譯歷史列表
  - 1.1 將現有的單句顯示區域 (originalText/translatedText) 改為可滾動的歷史列表容器
  - 1.2 設計句子項目的 HTML 模板結構，包含原文和譯文的左右分欄設計
  - 1.3 為句子項目添加必要的 data 屬性 (data-segment-id) 以支援動態更新
  - 1.4 保持現有的標題和控制按鈕不變，確保版面配置的一致性

- [x] 2. 實作前端翻譯歷史管理系統
  - 2.1 建立 TranslationHistory 類別來管理句子歷史狀態 (Map + Array 資料結構)
  - 2.2 實作 addNewSentence 方法來處理新句子的追加邏輯
  - 2.3 實作 updateExistingSentence 方法來處理基於 segment_id 和 replaces 的句子更新
  - 2.4 實作 DOM 操作方法來動態建立、更新和查找句子元素
  - 2.5 整合現有的 SSE 訊息處理邏輯，支援 transcription、partial、update 類型

- [x] 3. 重構 SSE 訊息處理和顯示邏輯
  - 3.1 修改 displayTranslation 函數，從單句更新改為歷史管理模式
  - 3.2 實作對 replaces 欄位的處理，確保句子更新而非新增
  - 3.3 加強對不同訊息類型的處理 (transcription vs update vs partial)
  - 3.4 確保向後相容性，維持現有 SSE 連線和錯誤處理機制

- [x] 4. 實作信心度視覺區分系統
  - 4.1 新增 CSS 類別來區分高信心度和低信心度句子的視覺樣式
  - 4.2 實作根據 confidence 值和 partial 狀態來動態設定句子樣式的邏輯
  - 4.3 設計句子更新時的視覺提示效果（如短暫的邊框高亮）
  - 4.4 確保顏色區分明顯但不影響可讀性

- [x] 5. 建立翻譯歷史列表的 CSS 樣式系統
  - 5.1 設計歷史列表容器的樣式 (可滾動、適當間距、深色主題一致性)
  - 5.2 建立句子項目的基礎樣式，保持左右分欄的原文/譯文配置
  - 5.3 實作信心度顏色系統 (低信心度：灰色系、高信心度：預設色系)
  - 5.4 新增句子更新的動畫效果樣式 (邊框高亮、淡入淡出等)
  - 5.5 確保響應式設計相容性，保持在不同螢幕尺寸下的可用性

- [x] 6. 整合測試和除錯
  - 6.1 測試新句子的正確追加和顯示
  - 6.2 測試句子更新機制的正確性 (基於 segment_id 和 replaces)
  - 6.3 測試信心度視覺區分的準確性
  - 6.4 驗證 SSE 斷線重連後的功能正常性
  - 6.5 檢查與現有功能的相容性，確保無破壞性變更

- [x] 7. 執行驗收測試
  - 7.1 使用 AI 讀取 acceptance.feature 檔案
  - 7.2 透過指令或 MCP 瀏覽器操作執行每個場景
  - 7.3 驗證所有場景通過並記錄結果