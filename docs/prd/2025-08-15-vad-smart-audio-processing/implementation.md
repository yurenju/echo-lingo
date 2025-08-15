# 實作計畫

## PRD 參考

**PRD 文件路徑：** `docs/prd/2025-08-15-vad-smart-audio-processing/prd.md`

> **重要提醒：** 實作過程中請經常參考 PRD 文件以了解：
>
> - 功能的商業目標和用戶價值
> - 完整的用戶故事和使用場景
> - 非功能性需求（性能、安全性等）
> - 系統架構和技術決策的背景脈絡

## 相關檔案

- `apps/backend/src/translator_service.py` - 核心音頻處理服務，需要重構以支援 VAD + 滑動窗口（已完成 VAD + 滑動窗口）
- `apps/backend/src/main.py` - Flask API 服務器，需要更新 SSE 事件格式（已完成）
- `apps/backend/requirements.txt` - 需要添加 VAD 套件依賴（已完成）
- `apps/backend/static/js/app.js` - 前端 JavaScript（已更新支援新的 API 格式）
- `acceptance.feature` - Gherkin 格式的驗收測試場景
- `apps/backend/src/vad_detector.py` - VAD 檢測模組（新增）
- `apps/backend/src/config.py` - 配置管理模組（新增）
- `apps/backend/src/audio_buffer.py` - 滑動窗口音頻緩衝模組（新增）
- `apps/backend/src/audio_processor.py` - 動態音頻處理模組（新增）
- `apps/backend/src/segment_tracker.py` - 音頻片段追蹤與去重模組（新增）
- `apps/backend/src/test_vad.py` - VAD 測試腳本（新增）
- `apps/backend/src/test_sliding_window.py` - 滑動窗口測試腳本（新增）
- `apps/backend/src/test_dynamic_processing.py` - 動態處理測試腳本（新增）
- `apps/backend/src/test_segment_tracking.py` - 片段追蹤測試腳本（新增）

## 任務

- [x] 1. 整合 VAD 套件並實作基本語音活動檢測
  - 1.1 在 requirements.txt 中添加 VAD 套件依賴（優先 webrtcvad，備選 silero-vad）
  - 1.2 在 TranslatorService 類別中初始化 VAD 模組
  - 1.3 實作基本的語音活動檢測函數，能夠識別語音開始和結束
  - 1.4 添加 VAD 敏感度配置選項，平衡延遲和準確性
  - 1.5 實作錯誤處理機制，當 VAD 套件不可用時回退到音量閾值檢測

- [x] 2. 實作滑動窗口音頻緩衝機制
  - 2.1 重構 capture_audio() 方法，從固定 2 秒改為動態滑動窗口
  - 2.2 實作 AudioBuffer 類別來管理滑動窗口（最大 15 秒容量）
  - 2.3 實作重疊音頻保留機制（1.5-3 秒重疊）
  - 2.4 添加音頻緩衝區大小限制和記憶體管理
  - 2.5 實作長時間靜音檢測（5 秒以上）和自動緩衝區清空

- [x] 3. 重構音頻處理邏輯以支援動態片段處理
  - 3.1 修改 process_audio() 方法以處理可變長度的音頻片段
  - 3.2 整合 VAD 檢測結果到處理決策中（檢測到停頓 + 3 秒最小長度觸發處理）
  - 3.3 實作 15 秒強制處理機制，避免記憶體累積
  - 3.4 保持與現有 Whisper + NLLB 模型的完全相容性
  - 3.5 優化 GPU 記憶體使用，確保長音頻片段不會造成 CUDA OOM

- [x] 4. 實作音頻片段 ID 和結果更新機制
  - 4.1 為每個音頻片段生成唯一 ID（timestamp + hash）
  - 4.2 實作片段追蹤機制，能夠識別哪些片段需要被更新的結果替換
  - 4.3 添加 "replaces" 欄位邏輯，支援新結果替換舊結果
  - 4.4 實作結果去重機制，避免重複或雷同的翻譯結果
  - 4.5 添加片段生命週期管理，定期清理過期的片段追蹤資訊

- [x] 5. 更新 API 事件格式和 SSE 實作
  - 5.1 修改 main.py 中的 SSE 事件格式，添加 segment_id 和 replaces 欄位
  - 5.2 實作 "update" 類型的 SSE 事件，用於翻譯結果更新
  - 5.3 確保 API 回傳單一最新翻譯結果（不需要歷史列表）
  - 5.4 保持現有的 /api/start, /api/stop, /api/status 介面不變
  - 5.5 添加詳細的 API 錯誤處理和日誌記錄

- [ ] 6. 整合測試和效能優化
  - 6.1 測試不同音頻來源（麥克風、系統音頻、YouTube 影片）
  - 6.2 驗證翻譯品質改善（減少重複和句子切斷）
  - 6.3 測試長時間連續翻譯的記憶體穩定性（15 分鐘以上）
  - 6.4 調優 VAD 參數以最佳化延遲 vs 準確度平衡
  - 6.5 確保所有錯誤情況下的優雅降級（VAD 失敗、模型載入失敗等）

- [ ] 7. 執行驗收測試
  - 7.1 使用 AI 讀取 acceptance.feature 檔案
  - 7.2 AI 讀取 test-data/baseline_2s_raw_data.txt 作為改善前基準數據
  - 7.3 AI 讀取 test-data/japanese_transcript.txt 和 chinese_reference.txt 作為參考標準
  - 7.4 用戶播放測試影片 (https://www.youtube.com/watch?v=C3oPjuudXas) 1-2分鐘
  - 7.5 AI 透過 MCP 瀏覽器觀察 console.log 中的即時翻譯結果
  - 7.6 AI 對比基準數據評估改善效果：轉錄準確度 20%→85%+、翻譯品質 15%→80%+
  - 7.7 AI 生成詳細的前後對比分析報告，量化 VAD+滑動窗口的改善效果

- [ ] 8. 清理測試檔案
  - 8.1 移除 test_vad.py 測試腳本
  - 8.2 移除 test_sliding_window.py 測試腳本
  - 8.3 移除 test_dynamic_processing.py 測試腳本
  - 8.4 移除 test_segment_tracking.py 測試腳本
  - 8.5 移除 test_sse_events.py 測試腳本
  - 8.6 清理任何開發過程中產生的臨時測試檔案
  - 8.7 確保只保留生產環境需要的檔案
  - 8.8 更新相關文件，移除測試檔案的引用