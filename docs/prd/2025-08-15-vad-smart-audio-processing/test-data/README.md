# 測試數據

## YouTube 影片測試基準

**測試影片：** https://www.youtube.com/watch?v=C3oPjuudXas

這個影片包含日文語音和中文字幕，將用作翻譯品質驗證的基準。

## 檔案說明

- `japanese_transcript.txt` - 影片的日文原始轉錄稿
- `chinese_reference.txt` - 影片的中文字幕（參考翻譯）
- `baseline_2s_raw_data.txt` - 2秒切割基準測試的原始翻譯數據（改善前）

## 測試方法

### 基準測試（已完成）
1. 使用 2 秒切割系統播放測試影片 1 分鐘
2. 記錄原始翻譯數據至 `baseline_2s_raw_data.txt`

### 改善後測試
1. 用戶使用 VAD + 滑動窗口系統播放同樣影片片段
2. AI 透過 MCP 瀏覽器觀察 console.log 中的翻譯結果
3. AI 對比 `baseline_2s_raw_data.txt` 中的基準數據
4. AI 參考 `japanese_transcript.txt` 和 `chinese_reference.txt` 評估準確度
5. AI 提供詳細的改善效果分析報告

## 評估指標

- **轉錄準確度**：日文語音識別的準確性
- **翻譯品質**：中文翻譯與參考字幕的相似度
- **語句完整性**：是否減少句子切斷和重複
- **響應延遲**：從語音到翻譯顯示的時間延遲