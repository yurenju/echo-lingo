# language: zh-TW
功能: MP3 檔案測試環境工具
  作為 開發人員
  我想要 使用 MP3 檔案測試系統的轉錄和翻譯功能
  以便 快速測試系統改善並分析切分邏輯

  背景:
    假設 系統已安裝所有必要的 Python 套件
    並且 Whisper 和 NLLB 模型已下載並可用
    並且 NVIDIA GPU 已正確設置（如果可用）

  場景: 基本 MP3 檔案處理
    假設 存在測試檔案 "fixtures/test-video.mp3"
    當 執行命令 "python apps/backend/src/test_mp3.py fixtures/test-video.mp3"
    那麼 程式應該成功執行並退出碼為 0
    並且 應該產生檔案 "fixtures/test-video.yaml"
    並且 YAML 檔案應該包含 "metadata" 區塊
    並且 YAML 檔案應該包含 "segments" 區塊
    並且 YAML 檔案應該包含 "statistics" 區塊

  場景: 自定義輸出路徑
    假設 存在測試檔案 "fixtures/test-video.mp3"
    當 執行命令 "python apps/backend/src/test_mp3.py fixtures/test-video.mp3 --output results/test-output.yaml"
    那麼 應該產生檔案 "results/test-output.yaml"
    並且 檔案路徑不應該是預設位置

  場景: VAD 切分邏輯驗證
    假設 存在測試檔案 "fixtures/test-video.mp3"
    當 執行命令 "python apps/backend/src/test_mp3.py fixtures/test-video.mp3"
    那麼 輸出的 YAML 檔案中每個片段應該包含以下資訊：
      | 欄位名稱           | 資料類型 |
      | id                | string  |
      | start_time        | float   |
      | end_time          | float   |
      | duration          | float   |
      | vad_info          | object  |
      | transcription     | object  |
      | translation       | string  |
      | processing_time_ms| number  |
    並且 每個片段的 duration 應該大於等於 3 秒
    並且 每個片段的 duration 應該小於等於 15 秒

  場景: 語言檢測和翻譯
    假設 存在包含日文音訊的檔案 "fixtures/test-video.mp3"
    當 執行命令 "python apps/backend/src/test_mp3.py fixtures/test-video.mp3"
    那麼 YAML 檔案中的片段應該檢測到語言為 "ja"
    並且 每個日文片段都應該有對應的繁體中文翻譯
    並且 翻譯欄位不應該為空或包含錯誤訊息

  場景: 進度顯示功能
    假設 存在測試檔案 "fixtures/test-video.mp3"
    當 執行命令 "python apps/backend/src/test_mp3.py fixtures/test-video.mp3"
    那麼 終端應該顯示處理進度資訊
    並且 進度資訊應該包含已處理的片段數量
    並且 進度資訊應該即時更新

  場景: 效能要求驗證
    假設 存在時長為 120 秒的檔案 "fixtures/test-video.mp3"
    當 執行命令 "python apps/backend/src/test_mp3.py fixtures/test-video.mp3"
    那麼 總處理時間應該少於 120 秒
    並且 YAML 檔案中的 "statistics.processing_time" 應該記錄實際處理時間
    並且 處理速度應該快於即時播放速度

  場景: 錯誤處理 - 檔案不存在
    假設 不存在檔案 "non-existent.mp3"
    當 執行命令 "python apps/backend/src/test_mp3.py non-existent.mp3"
    那麼 程式應該顯示錯誤訊息 "檔案不存在"
    並且 程式應該以非零退出碼結束

  場景: 錯誤處理 - 非 MP3 格式
    假設 存在非 MP3 檔案 "fixtures/document.txt"
    當 執行命令 "python apps/backend/src/test_mp3.py fixtures/document.txt"
    那麼 程式應該顯示錯誤訊息 "不支援的檔案格式"
    並且 程式應該以非零退出碼結束

  場景: 可配置的 VAD 參數
    假設 存在測試檔案 "fixtures/test-video.mp3"
    當 執行命令 "python apps/backend/src/test_mp3.py fixtures/test-video.mp3 --vad-aggressiveness 3"
    那麼 程式應該使用指定的 VAD 積極度設定
    並且 YAML 檔案的 metadata 應該記錄使用的 VAD 參數

  場景大綱: 不同音訊長度的處理
    假設 存在時長為 <duration> 秒的測試檔案
    當 執行測試工具處理該檔案
    那麼 處理時間應該少於 <max_time> 秒
    並且 應該產生有效的 YAML 輸出檔案

    例子:
      | duration | max_time |
      | 30       | 10       |
      | 60       | 20       |
      | 120      | 40       |
      | 300      | 100      |