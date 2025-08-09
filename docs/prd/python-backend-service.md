# PRD: Backend Service

## 概述

建立一個基於 Flask 的後端服務，將現有 POC 的即時語音翻譯功能包裝為 HTTP API，透過 SSE（Server-Sent Events）推送翻譯結果，並與 Turborepo 專案架構整合。

## 專案背景

- **現有資產**：已有可運作的 POC（`reference/local-translation-poc/translator.py`）
- **技術限制**：RTX 5090 需要特定版本的 PyTorch
- **整合需求**：需要與 Turborepo monorepo 架構整合

## 功能需求

### 核心功能

1. **翻譯服務管理**
   - 啟動翻譯服務（開始監聽音訊）
   - 停止翻譯服務
   - 查詢服務狀態

2. **即時翻譯推送**
   - 透過 SSE 即時推送識別的原文
   - 透過 SSE 即時推送翻譯結果
   - 包含語言識別資訊（日文/英文）

3. **音訊來源**
   - 支援麥克風輸入（手機擴音場景）
   - 支援系統音訊（YouTube 等）
   - 同時處理兩種音訊來源

4. **系統檢查（無互動）**
   - 檢查 Python 環境版本
   - 檢查 CUDA 可用性和 GPU 狀態
   - 檢查 PyTorch 版本（RTX 5090 相容性）
   - 檢查模型載入能力（Whisper、NLLB）
   - 檢查音訊裝置可用性
   - 輸出詳細檢查報告

### API 端點

```
POST   /api/start          # 啟動翻譯服務
POST   /api/stop           # 停止翻譯服務
GET    /api/status         # 取得服務狀態
GET    /api/translations  # SSE endpoint，推送翻譯結果
```

## 技術規格

### 程式碼規範

- **語言**：所有程式碼、註解、變數名、函數名等一律使用英文
- **命名**：遵循 Python PEP 8 規範（snake_case）
- **註解**：重要邏輯需有英文註解說明
- **錯誤訊息**：所有 log 和錯誤訊息使用英文
- **例外**：只有給使用者看的 UI 文字可使用中文

### 目錄結構

```
echo-lingo/
├── apps/
│   └── backend/
│       ├── .venv/             # Python 虛擬環境
│       ├── src/
│       │   ├── main.py        # Flask 應用入口
│       │   ├── translator.py  # 從 POC 移植的翻譯邏輯
│       │   ├── check_system.py # 系統檢查工具
│       │   ├── api/
│       │   │   ├── routes.py  # API 路由定義
│       │   │   └── sse.py     # SSE 處理邏輯
│       │   └── services/
│       │       └── audio.py   # 音訊處理服務
│       ├── requirements.txt    # Python 依賴
│       ├── package.json        # npm scripts 整合
│       ├── setup.py           # Python 專案設定
│       └── README.md
```

### 技術堆疊

- **框架**：Flask 3.0+（同步框架，與執行緒模型相容）
- **SSE**：Flask-SSE 或原生 Response streaming
- **執行緒**：標準 threading（無需處理 async/sync 轉換）
- **語音識別**：OpenAI Whisper (base model)
- **翻譯模型**：Facebook NLLB-200-distilled-600M
- **音訊處理**：PyAudioWPatch

### 依賴管理

#### Python 依賴（requirements.txt）
```txt
# Flask 相關
Flask>=3.0.0
Flask-CORS>=4.0.0
flask-sse>=1.0.0  # 選用，或使用原生 streaming

# ML 模型 - RTX 5090 特別處理
--extra-index-url https://download.pytorch.org/whl/nightly/cu124
torch>=2.6.0.dev20250108+cu124
torchaudio
torchvision

# 語音識別與翻譯
openai-whisper==20231117
transformers>=4.35.0
sentencepiece
sacremoses

# 音訊處理
PyAudioWPatch>=0.2.12.6
numpy
scipy

# 工具
colorama
python-dotenv
```

### Turborepo 整合

#### apps/backend/package.json
```json
{
  "name": "@echo-lingo/backend",
  "version": "1.0.0",
  "scripts": {
    "postinstall": "npm run ensure-venv && npm run pip-install",
    "dev": "npm run start-dev",
    "build": "echo 'Backend ready'",
    "start": "npm run activate && python src/main.py",
    "start-dev": "npm run activate && python src/main.py",
    "check": "npm run activate && python src/check_system.py",
    "ensure-venv": "python -m venv .venv 2>nul || python3 -m venv .venv",
    "pip-install": "npm run activate && pip install -r requirements.txt",
    "activate": ".venv\\Scripts\\activate.bat &&",
    "clean": "rmdir /s /q .venv 2>nul || true"
  }
}
```

#### 根目錄 package.json 調整
```json
{
  "scripts": {
    "dev": "turbo run dev",
    "build": "turbo run build",
    "check": "turbo run check"
  }
}
```
註：不需要特別的 install script，npm install 會自動觸發各 package 的 postinstall

#### turbo.json 調整
```json
{
  "pipeline": {
    "dev": {
      "cache": false
    },
    "build": {
      "outputs": [".venv/**"]
    },
    "check": {
      "cache": false
    }
  }
}
```
註：postinstall 會在 npm install 時自動執行，不需要額外的 dependsOn

## 實作細節

### 1. 主應用程式（main.py）

```python
from flask import Flask, Response, jsonify, request
from flask_cors import CORS
import json
import queue
import threading
from translator_service import TranslatorService

app = Flask(__name__)
CORS(app)  # Required for Electron

# Global instances
translator = TranslatorService()
result_queue = queue.Queue()
translator.result_queue = result_queue

@app.route('/api/start', methods=['POST'])
def start_translation():
    if not translator.running:
        translator.running = True
        # Start threads directly, no async handling needed
        threading.Thread(target=translator.capture_audio, daemon=True).start()
        threading.Thread(target=translator.process_audio, daemon=True).start()
    return jsonify({"status": "started"})

@app.route('/api/stop', methods=['POST'])
def stop_translation():
    translator.running = False
    return jsonify({"status": "stopped"})

@app.route('/api/status')
def get_status():
    return jsonify({"running": translator.running})

@app.route('/api/translations')
def translation_stream():
    def generate():
        while True:
            try:
                # Simple blocking read, no async needed
                result = result_queue.get(timeout=1)
                yield f"data: {json.dumps(result)}\n\n"
            except queue.Empty:
                # Send heartbeat
                yield f"data: {json.dumps({'type': 'heartbeat'})}\n\n"
    
    return Response(generate(), mimetype='text/event-stream')

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=False)
```

### 2. 系統檢查工具（check_system.py）

```python
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Non-interactive system check tool
Return value: 0 = all passed, 1 = has errors
"""

import sys
import torch
import json
from colorama import init, Fore, Style

init()  # Windows color support

class SystemChecker:
    def __init__(self):
        self.results = []
        
    def check_python(self):
        """Check Python version"""
        import sys
        version = sys.version
        passed = sys.version_info >= (3, 10)
        return {
            "name": "Python Version",
            "passed": passed,
            "info": version,
            "required": "3.10+"
        }
    
    def check_cuda(self):
        """Check CUDA and GPU availability"""
        if torch.cuda.is_available():
            device_name = torch.cuda.get_device_name(0)
            # Check specifically for RTX 5090
            is_5090 = "5090" in device_name
            return {
                "name": "CUDA/GPU",
                "passed": True,
                "info": f"{device_name} (VRAM: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f}GB)",
                "cuda_version": torch.version.cuda,
                "pytorch_version": torch.__version__,
                "is_rtx_5090": is_5090
            }
        return {
            "name": "CUDA/GPU",
            "passed": False,
            "info": "No CUDA device found"
        }
    
    def check_models(self):
        """Check model loading capabilities"""
        results = []
        
        # Check Whisper
        try:
            import whisper
            results.append({"model": "Whisper", "passed": True})
        except:
            results.append({"model": "Whisper", "passed": False})
        
        # Check Transformers
        try:
            from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
            results.append({"model": "NLLB", "passed": True})
        except:
            results.append({"model": "NLLB", "passed": False})
        
        return {
            "name": "ML Models",
            "passed": all(r["passed"] for r in results),
            "details": results
        }
    
    def check_audio(self):
        """Check audio devices"""
        try:
            import pyaudiowpatch as pyaudio
            p = pyaudio.PyAudio()
            device_count = p.get_device_count()
            
            # Find loopback device
            has_loopback = False
            for i in range(device_count):
                info = p.get_device_info_by_index(i)
                if 'loopback' in info['name'].lower():
                    has_loopback = True
                    break
            
            p.terminate()
            return {
                "name": "Audio Devices",
                "passed": True,
                "device_count": device_count,
                "has_loopback": has_loopback
            }
        except:
            return {
                "name": "Audio Devices", 
                "passed": False,
                "info": "PyAudioWPatch not installed"
            }
    
    def run_all_checks(self):
        """Run all system checks"""
        checks = [
            self.check_python(),
            self.check_cuda(),
            self.check_models(),
            self.check_audio()
        ]
        
        # Output results
        print("=" * 60)
        print("Echo Lingo Backend - System Check")
        print("=" * 60)
        
        all_passed = True
        for check in checks:
            status = f"{Fore.GREEN}[PASS]{Style.RESET_ALL}" if check["passed"] else f"{Fore.RED}[FAIL]{Style.RESET_ALL}"
            print(f"{status} {check['name']}")
            
            # Detailed info
            if "info" in check:
                print(f"  → {check['info']}")
            if "is_rtx_5090" in check and check["is_rtx_5090"]:
                print(f"  {Fore.YELLOW}→ RTX 5090 detected, using nightly PyTorch{Style.RESET_ALL}")
            
            if not check["passed"]:
                all_passed = False
        
        print("=" * 60)
        if all_passed:
            print(f"{Fore.GREEN}All checks passed!{Style.RESET_ALL}")
        else:
            print(f"{Fore.RED}Some checks failed. Please review the errors above.{Style.RESET_ALL}")
        
        # Also output JSON format for programmatic processing
        with open("check_results.json", "w") as f:
            json.dump(checks, f, indent=2)
        
        return 0 if all_passed else 1

if __name__ == "__main__":
    checker = SystemChecker()
    sys.exit(checker.run_all_checks())
```

重點功能：
- 無需使用者互動，自動執行所有檢查
- 彩色終端輸出，清楚顯示通過/失敗狀態
- 特別檢測 RTX 5090 並提示使用 nightly PyTorch
- 輸出 JSON 檔案供程式化處理
- 返回適當的 exit code（0=成功，1=失敗）
- **所有程式碼和註解使用英文**

### 3. SSE 推送架構（簡化版）

- 使用標準 queue.Queue（執行緒安全）
- 翻譯執行緒將結果放入 queue
- Flask SSE endpoint 使用阻塞式讀取
- 無需處理 async/await 複雜性

### 4. 狀態管理

- 使用全域變數管理翻譯服務狀態
- 確保執行緒安全（使用 threading.Lock）
- 防止重複啟動/停止

## 開發步驟

### Phase 1：基礎架構（第 1-2 天）
1. 建立專案結構
2. 設定 package.json with postinstall
3. 實作 check_system.py 檢查工具
4. 執行 `npm install` 自動安裝 Python 依賴
5. 執行 `npm run check` 驗證環境

### Phase 2：移植 POC（第 3-4 天）
1. 將 translator.py 重構為服務類別
2. 分離音訊處理邏輯
3. 實作非同步包裝器

### Phase 3：API 實作（第 5-6 天）
1. 實作 FastAPI 路由
2. 建立 SSE endpoint
3. 實作控制 API（start/stop/status）

### Phase 4：手動測試（第 7 天）
1. 執行 `npm run check` 確認環境
2. 手動測試音訊捕捉功能
3. 測試完整翻譯流程
4. 驗證 SSE 即時推送

## 成功指標

1. **功能完整**：POC 所有功能都能透過 API 使用
2. **即時性**：SSE 延遲 < 100ms（不含模型處理時間）
3. **穩定性**：可連續運行 1 小時不中斷
4. **整合度**：`npm install` 可自動設定 Python 環境

## 風險與緩解

### 風險 1：RTX 5090 相容性
- **問題**：PyTorch 可能不支援最新 GPU
- **緩解**：使用 nightly build，必要時降級 CUDA 版本

### 風險 2：執行緒管理（已解決）
- **原問題**：FastAPI 的非同步模型與執行緒模型衝突
- **解決方案**：改用 Flask（同步框架），完美相容執行緒模型
- **優點**：程式碼更簡單，無需處理 async/sync 轉換

### 風險 3：記憶體使用
- **問題**：模型載入佔用大量 VRAM
- **緩解**：延遲載入模型，提供清理機制

## 測試計劃

### 自動化檢查
- 執行 `npm run check` 驗證環境設定
- 確認 RTX 5090 被正確識別
- 驗證 PyTorch 版本相容性
- 確認音訊裝置可被偵測

### 手動測試
- 啟動服務，測試 API endpoints
- 播放 YouTube 影片，確認系統音訊捕捉
- 使用麥克風說話，確認即時轉錄
- 驗證 SSE 即時推送翻譯結果

## 交付項目

1. **原始碼**：完整的後端服務
2. **系統檢查工具**：可透過 `npm run check` 執行的檢查工具
3. **整合**：與 Turborepo 完整整合
4. **簡單文件**：README 說明如何啟動和測試

## 時程估計

- **總時程**：7 個工作天
- **里程碑 1**（第 2 天）：基礎架構完成
- **里程碑 2**（第 4 天）：POC 移植完成
- **里程碑 3**（第 6 天）：API 實作完成
- **最終交付**（第 7 天）：測試完成，可部署版本

## 附註

### RTX 5090 PyTorch 安裝指令

```bash
# 使用 nightly build 支援最新 GPU
pip install --pre torch torchvision torchaudio --index-url https://download.pytorch.org/whl/nightly/cu124
```

### 開發環境需求

- Windows 11
- Python 3.10+
- CUDA Toolkit 12.4+
- Node.js 18+
- Git

### 參考資源

- [FastAPI SSE 文件](https://github.com/encode/starlette/blob/master/starlette/responses.py)
- [PyTorch Nightly Builds](https://pytorch.org/get-started/locally/)
- [Turborepo Python 整合範例](https://turbo.build/repo/docs/handbook/tools/python)