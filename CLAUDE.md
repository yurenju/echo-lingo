# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Echo Lingo is a real-time speech transcription and translation application that captures audio from microphone and system sources, transcribes Japanese/English speech using Whisper, and translates to Traditional Chinese using NLLB models. The project is currently in Phase 0 - a web application with a Python Flask backend serving both API and static files.

## Architecture

This is a Turborepo monorepo with the following structure:

- **apps/backend**: Python Flask backend that provides both API endpoints and static file serving
  - Core translation service using OpenAI Whisper + Facebook NLLB models
  - SSE (Server-Sent Events) for real-time translation streaming
  - Static web frontend (HTML/CSS/JavaScript)
  - Python virtual environment setup with CUDA support
- **packages/**: Currently empty, reserved for shared packages
- **reference/**: Contains the original POC implementation for reference

## Development Commands

### Root Level (Turborepo)
```bash
# Install all dependencies (includes Python venv setup)
npm install

# Start development (all apps)
turbo dev

# Build all apps
turbo build

# Run linting
turbo lint

# Type checking
turbo check-types

# Format code
npm run format
```

### Backend Specific
```bash
# Check system requirements (GPU, CUDA, models, audio)
npm run check

# Start backend development server
npm run dev  # or: turbo dev --filter=backend

# Manual Python environment setup (if needed)
npm run ensure-venv
npm run pip-install-torch  # PyTorch with CUDA support
npm run pip-install

# Clean Python environment
npm run clean
```

## System Requirements

- **OS**: Windows 11
- **Python**: 3.10+
- **GPU**: NVIDIA with CUDA support (optimized for RTX 5090)
- **CUDA Toolkit**: Required for GPU acceleration
- **Node.js**: 18+ (specified in package.json engines)

## Key Technologies

### Backend (Python)
- **Flask**: Web server providing both API and static file serving
- **OpenAI Whisper**: Speech recognition (base model, auto-detects Japanese/English)
- **Facebook NLLB-200**: Translation model (distilled-600M, translates to Traditional Chinese)
- **PyAudioWPatch**: Windows audio capture (microphone + WASAPI loopback for system audio)
- **Flask-CORS**: Configured for local access only (127.0.0.1, localhost)

### Frontend (Web)
- **Pure HTML/CSS/JavaScript**: No frameworks, served as static files by Flask
- **Server-Sent Events (SSE)**: Real-time translation streaming
- **EventSource API**: Client-side SSE handling

## Development Workflow

1. **First-time setup**: Run `npm install` from root - this sets up Python venv and installs all dependencies
2. **System check**: Run `npm run check` to verify GPU, CUDA, and audio setup
3. **Start development**: Run `turbo dev` or `npm run dev` from backend directory
4. **Access application**: Open `http://127.0.0.1:8000` in browser
5. **Frontend development**: Edit files in `apps/backend/static/`, refresh browser to see changes

## API Endpoints

- `GET /` - Serves static frontend (index.html)
- `GET /api/health` - Health check
- `POST /api/start` - Start translation service
- `POST /api/stop` - Stop translation service  
- `GET /api/status` - Service status
- `GET /api/translations` - SSE stream for real-time translations

## Testing Audio Setup

The backend includes system checking tools:
- `apps/backend/src/check_system.py` - Verifies Python, CUDA, models, and audio devices
- Run via `npm run check` to diagnose setup issues

## Security

- Backend is configured to only accept connections from 127.0.0.1 and localhost
- CORS is restricted to local origins only
- All model processing happens locally (no external API calls)

## Model Management

- **First run**: Models are automatically downloaded (~2-5GB total)
- **Cache location**: Models cached in `~/.cache/` directory
- **CUDA optimization**: Uses PyTorch nightly build for RTX 5090 compatibility

## Troubleshooting

- **No CUDA device**: Check NVIDIA drivers and CUDA toolkit installation
- **Audio capture issues**: Verify Windows audio service and microphone permissions
- **Model loading**: Ensure internet connection for first-time download
- **Virtual environment**: Use `npm run clean` and `npm install` to rebuild Python environment