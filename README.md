# Echo Lingo

實時語音轉錄與翻譯應用程式，專為日語內容優化。使用先進的語音活動檢測和滑動窗口技術，提供高品質的即時語音轉錄和傳統中文翻譯。

## ✨ 主要功能

- **智能語音處理**: VAD (語音活動檢測) + 滑動窗口技術
- **高精度轉錄**: Whisper small 模型，專為日語優化
- **雙步翻譯**: 日語 → 英語 → 繁體中文的高品質翻譯
- **即時反饋**: 低信心度結果的部分顯示（帶「...」標示）
- **多音源支援**: 麥克風 + 系統音頻同時捕獲
- **本地處理**: 所有處理都在本地進行，無需外部 API

## 🏗️ 架構

這是一個 Turborepo 單體倉庫：

```
apps/
├── backend/          # Python Flask 後端
│   ├── src/          # 核心翻譯服務
│   └── static/       # 前端檔案（HTML/CSS/JavaScript）
packages/             # 共享套件（目前為空）
reference/            # 原始 POC 實作參考
docs/                 # 文件和開發記錄
```

## 🚀 快速開始

### 系統需求

- **作業系統**: Windows 11
- **Python**: 3.10+
- **GPU**: NVIDIA GPU 搭配 CUDA 支援（針對 RTX 5090 優化）
- **Node.js**: 18+

### 安裝

```bash
# 安裝所有依賴（包含 Python 虛擬環境設置）
npm install

# 檢查系統需求（GPU、CUDA、模型、音頻設備）
npm run check

# 啟動開發伺服器
turbo dev
# 或僅啟動後端
npm run dev --filter=backend
```

### 使用

1. 開啟瀏覽器到 `http://127.0.0.1:8000`
2. 點擊「開始」按鈕開始語音捕獲
3. 播放日語音頻或對著麥克風說話
4. 即時查看轉錄和翻譯結果

## 🔧 開發指令

### 根目錄（Turborepo）
```bash
turbo dev        # 啟動所有應用
turbo build      # 建置所有應用
turbo lint       # 執行 linting
turbo check-types # 類型檢查
npm run format   # 格式化代碼
```

### 後端專用
```bash
npm run check           # 檢查系統需求
npm run dev             # 啟動後端開發伺服器
npm run ensure-venv     # 手動設置 Python 環境
npm run pip-install-torch # 安裝 PyTorch（CUDA 支援）
npm run clean           # 清理 Python 環境
```

## 🎯 技術亮點

### 語音處理
- **VAD 技術**: WebRTC VAD 用於準確的語音活動檢測
- **滑動窗口**: 3-15 秒動態音頻片段，2 秒重疊上下文
- **智能分段**: 基於語音比例和停頓檢測的自適應處理

### AI 模型
- **Whisper Small**: 244M 參數，比 base 模型準確度大幅提升
- **NLLB-200**: Facebook 的多語言翻譯模型，支援繁體中文
- **兩步翻譯**: 日語 → 英語 → 繁體中文，確保翻譯品質

### 前端體驗
- **SSE 串流**: 即時結果推送
- **部分結果**: 低信心度結果帶「...」標示
- **結果更新**: 智能去重和片段替換機制

## 📊 效能特色

- **GPU 加速**: 針對 NVIDIA GPU 優化，特別是 RTX 5090
- **記憶體管理**: 動態 GPU 記憶體清理和優化
- **本地處理**: 無網路延遲，隱私保護
- **即時處理**: 低延遲語音轉錄和翻譯

## 🔒 安全性

- **本地限制**: 僅接受 127.0.0.1 和 localhost 連線
- **CORS 保護**: 限制本地來源
- **本地模型**: 所有處理在本地進行，無外部 API 呼叫

## 📝 API 端點

- `GET /` - 提供靜態前端
- `GET /api/health` - 健康檢查
- `POST /api/start` - 啟動翻譯服務
- `POST /api/stop` - 停止翻譯服務
- `GET /api/status` - 服務狀態
- `GET /api/translations` - SSE 即時翻譯串流

## 🧪 測試工具

### MP3 檔案測試

使用 MP3 測試工具來測試音頻檔案的轉錄和翻譯功能：

```bash
# 基本使用
python apps/backend/src/test_mp3.py fixtures/test-video.mp3

# 指定輸出檔案
python apps/backend/src/test_mp3.py fixtures/test-video.mp3 --output results/output.yaml

# 調整 VAD 參數
python apps/backend/src/test_mp3.py fixtures/test-video.mp3 --vad-aggressiveness 3 --min-segment-duration 5

# 使用不同的 Whisper 模型
python apps/backend/src/test_mp3.py fixtures/test-video.mp3 --whisper-model base

# 停用 GPU（使用 CPU）
python apps/backend/src/test_mp3.py fixtures/test-video.mp3 --no-gpu

# 啟用詳細日誌
python apps/backend/src/test_mp3.py fixtures/test-video.mp3 --verbose
```

測試工具功能：
- 使用與即時模式相同的 VAD 分段邏輯處理 MP3 檔案
- 生成包含詳細片段資訊的 YAML 輸出
- 顯示處理統計資料（速度、信心度等）
- 支援批次處理，速度快於即時播放

## 🛠️ 故障排除

### 常見問題
- **無 CUDA 設備**: 檢查 NVIDIA 驅動程式和 CUDA toolkit 安裝
- **音頻捕獲問題**: 驗證 Windows 音頻服務和麥克風權限
- **模型載入**: 首次使用需要網路連線下載模型
- **虛擬環境**: 使用 `npm run clean` 和 `npm install` 重建 Python 環境

### 系統檢查
```bash
npm run check  # 診斷 GPU、CUDA、模型和音頻設備
```

## 📈 模型管理

- **首次執行**: 模型自動下載（約 2-5GB）
- **快取位置**: 模型快取在 `~/.cache/` 目錄
- **CUDA 優化**: 使用 PyTorch nightly build 確保 RTX 5090 相容性

## 🤝 貢獻

這是一個正在開發中的專案。如需了解實作細節，請參閱 `docs/` 目錄中的開發文件。

## 📄 授權

MIT License