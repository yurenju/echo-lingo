# Echo Lingo Backend

Real-time speech transcription and translation backend service.

## Features

- Real-time audio capture (microphone + system audio)
- Speech recognition (Japanese/English) using Whisper
- Translation to Traditional Chinese using NLLB
- SSE (Server-Sent Events) for real-time updates
- Flask REST API

## Setup

### Prerequisites

- Python 3.10+
- NVIDIA GPU (RTX 5090 supported)
- CUDA Toolkit installed
- Windows 11

### Installation

From the root directory:

```bash
npm install
```

This will automatically:
1. Create Python virtual environment
2. Install all Python dependencies

### Manual Setup (if needed)

```bash
cd apps/backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

### Check System Requirements

```bash
npm run check
```

This will verify:
- Python version
- CUDA/GPU availability
- Model dependencies
- Audio devices

### Start Development Server

```bash
npm run dev
```

The server will start on `http://localhost:8000`

## API Endpoints

- `GET /api/health` - Health check
- `POST /api/start` - Start translation service
- `POST /api/stop` - Stop translation service
- `GET /api/status` - Get service status
- `GET /api/translations` - SSE stream for translations

## SSE Event Format

```javascript
{
  "type": "transcription",
  "language": "ja",  // or "en"
  "text": "Original text",
  "translation": "繁體中文翻譯",
  "timestamp": 1234567890.123
}
```

## Testing

### Test Audio Capture

1. Start the server: `npm run dev`
2. Open browser: `http://localhost:8000/api/health`
3. Start translation: 
   ```bash
   curl -X POST http://localhost:8000/api/start
   ```
4. Monitor SSE stream:
   ```bash
   curl http://localhost:8000/api/translations
   ```

### Test with YouTube

1. Start the server
2. Start translation service
3. Play a YouTube video in Japanese or English
4. Watch translations appear in SSE stream


## Troubleshooting

### No CUDA Device Found

- Check NVIDIA drivers are installed
- For RTX 5090, ensure using PyTorch nightly build

### No Audio Devices

- Check Windows audio settings
- Ensure microphone permissions are granted
- WASAPI loopback requires Windows audio service running

### Models Not Loading

- First run downloads models (~2-5GB)
- Check internet connection
- Models cached in `~/.cache/`

## Environment Variables

Create `.env` file for custom settings:

```env
LOG_LEVEL=INFO
WHISPER_MODEL=base  # tiny, base, small, medium, large
```