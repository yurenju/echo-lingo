# PRD: 後端靜態網頁服務整合

## 概述

將現有的 Flask 後端服務擴展，增加靜態網頁服務功能，讓使用者可以直接透過瀏覽器使用 Echo Lingo，無需額外的 Electron 包裝。這個架構簡化了開發流程，提供更好的除錯體驗，並為未來的 Electron 整合奠定基礎。

## 專案背景

- **現有成果**：已完成基於 Flask 的後端 API 服務（`apps/backend`）
- **原始計畫**：開發 Electron wrapper 作為桌面應用程式
- **新方向**：直接在後端提供靜態網頁服務，實現瀏覽器直接存取
- **主要優勢**：
  - 簡化開發和除錯流程（直接在瀏覽器開發）
  - 提升安全性（前後端同源，可限制僅本地存取）
  - 降低部署複雜度（單一服務即可運行）

## 目標

1. **統一服務架構**：將 API 和靜態網頁整合在同一個 Flask 服務中
2. **瀏覽器直接使用**：使用者開啟瀏覽器訪問 `http://127.0.0.1:8000` 即可使用
3. **開發友善**：修改前端程式碼後重新整理即可看到變更，無需重啟服務
4. **安全限制**：預設只允許本地存取，保護使用者隱私

## 使用者故事

1. **作為使用者**，我想要打開瀏覽器輸入 `http://127.0.0.1:8000` 就能使用翻譯功能，這樣我不需要安裝額外的桌面應用程式
2. **作為使用者**，我想要點擊「開始」按鈕就能看到即時翻譯結果，操作簡單直覺
3. **作為開發者**，我想要修改前端程式碼後重新整理瀏覽器就能看到變更，提升開發效率
4. **作為使用者**，我想要服務只能從本機存取，確保我的翻譯內容不會洩漏

## 功能需求

### 1. 後端服務擴展

1.1 **靜態檔案服務**
- Flask 應用程式提供靜態檔案服務
- 服務路徑：`/` 根路徑提供 `index.html`
- 靜態資源：自動服務 CSS、JavaScript 檔案
- 檔案位置：`apps/backend/static/` 目錄

1.2 **安全性設定**
- 綁定地址：僅監聽 `127.0.0.1`（本地存取）
- CORS 設定：只允許來自 `http://127.0.0.1:8000` 的請求
- 不需要額外的認證機制

1.3 **API 調整**
- 保持現有的 API endpoint（`/api/start`、`/api/stop`、`/api/status`）
- 調整 SSE endpoint（`/api/translations`）的資料格式以配合前端需求

### 2. 前端網頁應用

2.1 **技術架構**
- 純 HTML/CSS/JavaScript（無框架）
- 使用原生 EventSource API 接收 SSE
- 使用原生 Fetch API 發送 HTTP 請求

2.2 **使用者介面**
- 極簡設計，專注於功能性
- 主要元件：
  - 開始/停止按鈕（切換式）
  - 翻譯顯示區域（原文 + 譯文）
  - 連線狀態指示（連線中/已斷線）

2.3 **核心功能**
- 點擊開始按鈕：呼叫 `/api/start` 並建立 SSE 連線
- 點擊停止按鈕：呼叫 `/api/stop` 並關閉 SSE 連線
- 即時顯示翻譯：接收 SSE 資料並更新畫面
- 狀態管理：追蹤服務狀態並更新 UI

### 3. 目錄結構

```
apps/backend/
├── static/                    # 新增：靜態檔案目錄
│   ├── index.html             # 主頁面
│   ├── css/
│   │   └── app.css           # 樣式檔
│   └── js/
│       └── app.js            # 前端邏輯
├── src/
│   ├── main.py               # 修改：加入靜態檔案服務
│   ├── translator_service.py # 現有翻譯服務
│   └── check_system.py       # 現有系統檢查
├── requirements.txt           # 不需變更
└── package.json              # 不需變更
```

## 非目標（範圍外）

- 不實作使用者認證或多使用者支援
- 不實作翻譯歷史記錄
- 不實作音訊來源選擇（先使用預設的兩者同時）
- 不實作字幕樣式自訂
- 不實作自動重連機制（使用者手動重新整理即可）
- 不實作熱重載（hot reload）

## 技術規格

### 後端修改

#### main.py 調整
```python
from flask import Flask, Response, jsonify, request, send_from_directory
from flask_cors import CORS
import os

app = Flask(__name__, static_folder='../static')
# CORS 只允許本地存取
CORS(app, origins=['http://127.0.0.1:8000', 'http://localhost:8000'])

# 靜態檔案服務
@app.route('/')
def index():
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/<path:path>')
def static_files(path):
    # 如果路徑是 API 則跳過
    if path.startswith('api/'):
        return "Not Found", 404
    return send_from_directory(app.static_folder, path)

# 現有 API endpoints 保持不變...

if __name__ == "__main__":
    # 只綁定本地地址
    app.run(host="127.0.0.1", port=8000, debug=False)
```

#### SSE 資料格式調整
```javascript
// 新格式（加入更多資訊）
{
    "type": "translation",  // 或 "heartbeat"
    "original": "Hello world",
    "translated": "你好世界",
    "language": "en",
    "timestamp": 1234567890
}
```

### 前端實作

#### index.html 結構
```html
<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <title>Echo Lingo</title>
    <link rel="stylesheet" href="/css/app.css">
</head>
<body>
    <div class="container">
        <header>
            <h1>Echo Lingo 即時翻譯</h1>
            <div class="status-indicator">
                <span id="status">未連線</span>
            </div>
        </header>
        
        <div class="controls">
            <button id="toggleBtn" class="btn-primary">開始</button>
        </div>
        
        <div class="translation-area">
            <div class="original-text">
                <h3>原文</h3>
                <div id="originalText"></div>
            </div>
            <div class="translated-text">
                <h3>譯文</h3>
                <div id="translatedText"></div>
            </div>
        </div>
    </div>
    
    <script src="/js/app.js"></script>
</body>
</html>
```

#### app.js 核心邏輯
```javascript
class TranslationClient {
    constructor() {
        this.eventSource = null;
        this.isRunning = false;
        this.initializeUI();
    }
    
    initializeUI() {
        const toggleBtn = document.getElementById('toggleBtn');
        toggleBtn.addEventListener('click', () => this.toggle());
    }
    
    async toggle() {
        if (this.isRunning) {
            await this.stop();
        } else {
            await this.start();
        }
    }
    
    async start() {
        try {
            const response = await fetch('/api/start', { method: 'POST' });
            if (response.ok) {
                this.connectSSE();
                this.isRunning = true;
                this.updateUI('running');
            }
        } catch (error) {
            console.error('Failed to start:', error);
        }
    }
    
    async stop() {
        try {
            await fetch('/api/stop', { method: 'POST' });
            this.disconnectSSE();
            this.isRunning = false;
            this.updateUI('stopped');
        } catch (error) {
            console.error('Failed to stop:', error);
        }
    }
    
    connectSSE() {
        this.eventSource = new EventSource('/api/translations');
        
        this.eventSource.onmessage = (event) => {
            const data = JSON.parse(event.data);
            if (data.type === 'translation') {
                this.displayTranslation(data);
            }
        };
        
        this.eventSource.onerror = () => {
            this.updateUI('error');
        };
    }
    
    disconnectSSE() {
        if (this.eventSource) {
            this.eventSource.close();
            this.eventSource = null;
        }
    }
    
    displayTranslation(data) {
        document.getElementById('originalText').textContent = data.original;
        document.getElementById('translatedText').textContent = data.translated;
    }
    
    updateUI(status) {
        const statusElement = document.getElementById('status');
        const toggleBtn = document.getElementById('toggleBtn');
        
        switch(status) {
            case 'running':
                statusElement.textContent = '連線中';
                statusElement.className = 'status-connected';
                toggleBtn.textContent = '停止';
                break;
            case 'stopped':
                statusElement.textContent = '未連線';
                statusElement.className = 'status-disconnected';
                toggleBtn.textContent = '開始';
                break;
            case 'error':
                statusElement.textContent = '連線錯誤';
                statusElement.className = 'status-error';
                break;
        }
    }
}

// 初始化
document.addEventListener('DOMContentLoaded', () => {
    new TranslationClient();
});
```

#### app.css 基本樣式
```css
* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: 'Microsoft JhengHei', sans-serif;
    background: #1a1a1a;
    color: #ffffff;
    min-height: 100vh;
}

.container {
    max-width: 1200px;
    margin: 0 auto;
    padding: 2rem;
}

header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 2rem;
}

h1 {
    font-size: 2rem;
}

.status-indicator {
    padding: 0.5rem 1rem;
    border-radius: 20px;
    background: #333;
}

.status-connected {
    color: #4CAF50;
}

.status-disconnected {
    color: #999;
}

.status-error {
    color: #f44336;
}

.controls {
    text-align: center;
    margin: 2rem 0;
}

.btn-primary {
    background: #2196F3;
    color: white;
    border: none;
    padding: 1rem 3rem;
    font-size: 1.2rem;
    border-radius: 8px;
    cursor: pointer;
    transition: background 0.3s;
}

.btn-primary:hover {
    background: #1976D2;
}

.translation-area {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 2rem;
    margin-top: 3rem;
}

.original-text, .translated-text {
    background: #2a2a2a;
    padding: 2rem;
    border-radius: 8px;
    min-height: 200px;
}

.original-text h3, .translated-text h3 {
    margin-bottom: 1rem;
    color: #999;
    font-size: 1rem;
}

#originalText, #translatedText {
    font-size: 1.5rem;
    line-height: 1.8;
}
```

## 開發步驟

### Phase 1：後端調整（第 1 天）
1. 修改 `main.py` 加入靜態檔案服務
2. 調整 CORS 設定
3. 修改 SSE 資料格式
4. 測試 API 相容性

### Phase 2：前端開發（第 2-3 天）
1. 建立 `static` 目錄結構
2. 實作 `index.html` 頁面
3. 開發 `app.js` 前端邏輯
4. 設計 `app.css` 樣式

### Phase 3：整合測試（第 4 天）
1. 測試開始/停止功能
2. 驗證 SSE 即時推送
3. 確認安全限制（只能本地存取）
4. Chrome 瀏覽器相容性測試

## 成功指標

1. **易用性**：開啟瀏覽器輸入網址即可使用，無需其他設定
2. **即時性**：翻譯結果延遲 < 100ms（不含模型處理時間）
3. **穩定性**：可連續運行 30 分鐘不中斷
4. **安全性**：確認只能從 127.0.0.1 存取
5. **開發體驗**：修改前端程式碼後重新整理即可看到變更

## 風險與緩解

### 風險 1：瀏覽器 SSE 限制
- **問題**：瀏覽器可能限制 SSE 連線數量
- **緩解**：確保同時只有一個 SSE 連線

### 風險 2：CORS 問題
- **問題**：前後端同源但可能仍有 CORS 問題
- **緩解**：正確設定 Flask-CORS，明確指定允許的來源

### 風險 3：靜態檔案快取
- **問題**：瀏覽器快取可能導致看不到更新
- **緩解**：開發時使用瀏覽器的無快取重新整理（Ctrl+Shift+R）

## 測試計劃

### 功能測試
1. 訪問 `http://127.0.0.1:8000` 可看到頁面
2. 點擊開始按鈕，服務啟動且狀態更新
3. 播放 YouTube 影片或說話，翻譯即時顯示
4. 點擊停止按鈕，服務停止且清空顯示
5. 嘗試從外部 IP 存取，確認被拒絕

### 開發測試
1. 修改 HTML，重新整理看到變更
2. 修改 CSS，重新整理看到樣式變更
3. 修改 JavaScript，重新整理功能正常

## 交付項目

1. **修改的 main.py**：加入靜態檔案服務
2. **前端檔案**：完整的 HTML/CSS/JavaScript
3. **更新的文件**：說明如何使用新的 Web 介面
4. **測試報告**：確認所有功能正常運作

## 未來擴展

1. **Phase 1 完成後**：可考慮加入音訊來源選擇
2. **Electron 整合**：Web 應用完成後，簡單包裝即可成為桌面應用
3. **進階功能**：字幕樣式調整、翻譯歷史等功能

## 時程估計

- **總時程**：4 個工作天
- **Day 1**：後端服務調整
- **Day 2-3**：前端開發
- **Day 4**：整合測試與文件

## 附註

### 為什麼選擇這個架構

1. **開發效率**：直接在瀏覽器開發，立即看到結果
2. **部署簡單**：單一服務，無需管理多個程序
3. **安全性高**：前後端同源，預設本地限制
4. **未來彈性**：容易轉換為 Electron 應用或雲端服務

### 相關文件

- 原始 PRD：`docs/prd/python-backend-service.md`
- 專案目標：`docs/goal.md`
- 現有後端：`apps/backend/`