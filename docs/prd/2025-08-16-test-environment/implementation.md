# 實作計畫

## PRD 參考

**PRD 文件路徑：** `docs/prd/2025-08-16-test-environment/prd.md`

> **重要提醒：** 實作過程中請經常參考 PRD 文件以了解：
>
> - 功能的商業目標和用戶價值
> - 完整的用戶故事和使用場景
> - 非功能性需求（性能、安全性等）
> - 系統架構和技術決策的背景脈絡

## 相關檔案

- `apps/backend/src/test_mp3.py` - 主要測試工具程式（已建立）
- `apps/backend/src/batch_processor.py` - 批次音訊處理模組（已建立）
- `apps/backend/src/vad_detector.py` - 現有 VAD 檢測模組（複用）
- `apps/backend/src/audio_buffer.py` - 現有音訊緩衝區管理（複用）
- `apps/backend/src/audio_processor.py` - 現有音訊處理邏輯（複用）
- `apps/backend/src/segment_tracker.py` - 現有片段追蹤器（複用）
- `apps/backend/src/config.py` - 現有配置管理（已擴展）
- `apps/backend/requirements.txt` - Python 相依性清單（更新）
- `acceptance.feature` - Gherkin 格式的驗收測試場景

## 任務

- [x] 1. 設置專案相依性和環境準備
  - 1.1 進入 backend 虛擬環境：`cd apps/backend` 然後激活 `.venv`
  - 1.2 安裝新的相依套件：`.venv/Scripts/python.exe -m pip install librosa pyyaml`
  - 1.3 使用 pip freeze 獲取已安裝套件的確切版本：`.venv/Scripts/python.exe -m pip freeze | findstr "librosa pyyaml"`
  - 1.4 將新套件及其版本添加到 `requirements.txt`（使用 pip freeze 顯示的確切版本）
  - 1.5 確認現有的 PyTorch、Whisper、transformers 等相依性正常運作
  - 1.6 測試套件安裝：`.venv/Scripts/python.exe -c "import librosa, yaml; print('套件安裝成功')`

- [x] 2. 建立批次音訊處理器模組
  - 2.1 創建 `batch_processor.py` 模組，實作 `BatchAudioProcessor` 類別
  - 2.2 實作 MP3 檔案讀取功能，使用 librosa 載入音訊並轉換為 16kHz float32 格式
  - 2.3 實作批次切分邏輯，複用 `VADDetector` 和 `AudioBuffer` 但不使用即時串流
  - 2.4 實作快速處理模式，一次性處理整個音訊檔案而非逐塊讀取
  - 2.5 添加記憶體管理邏輯，對長音訊檔案進行分段處理

- [x] 3. 重構並擴展配置管理系統
  - 3.1 擴展 `config.py` 添加測試工具專用配置類別 `TestConfig`
  - 3.2 實作可配置的 VAD 參數（積極度、最小/最大片段長度、停頓閾值）
  - 3.3 添加輸出格式配置（YAML 結構、欄位選擇）
  - 3.4 實作命令列參數覆蓋機制，允許透過參數調整配置

- [x] 4. 實作主要測試程式和命令列介面
  - 4.1 創建 `test_mp3.py` 主程式，實作命令列參數解析（使用 argparse）
  - 4.2 整合模型載入邏輯，複用現有的 Whisper 和 NLLB 模型初始化
  - 4.3 實作主要處理流程：讀取 MP3 → 切分 → 轉錄 → 翻譯 → 輸出
  - 4.4 添加進度顯示功能，使用 tqdm 或自定義進度條
  - 4.5 實作錯誤處理和驗證（檔案存在性、格式檢查、模型載入失敗）

- [ ] 5. 實作 YAML 日誌輸出系統
  - 5.1 設計並實作 YAML 輸出格式化器，符合 PRD 規定的結構
  - 5.2 實作片段資訊記錄，包含所有必要的 metadata（時間、置信度、VAD 資訊）
  - 5.3 添加處理統計資訊計算（總片段數、平均置信度、處理時間）
  - 5.4 實作決策過程日誌記錄（為何切分、speech_ratio、silence_duration）
  - 5.5 確保 YAML 輸出的可讀性和機器解析友好性

- [ ] 6. 優化 GPU 使用和效能
  - 6.1 實作 GPU 自動檢測和選擇邏輯（優先使用 NVIDIA GPU）
  - 6.2 添加批次推理優化，充分利用 GPU 並行處理能力
  - 6.3 實作 GPU 記憶體清理機制，每個片段處理後釋放不需要的張量
  - 6.4 添加效能計時器，記錄每個處理階段的時間消耗
  - 6.5 確保處理速度快於即時播放（目標：5-10 倍速）

- [ ] 7. 執行驗收測試
  - 7.1 使用 AI 讀取 acceptance.feature 檔案
  - 7.2 透過指令或 MCP 瀏覽器操作執行每個場景
  - 7.3 驗證所有場景通過並記錄結果
  - 7.4 確認輸出的 YAML 格式正確且包含所有必要資訊
  - 7.5 驗證處理速度符合效能要求
