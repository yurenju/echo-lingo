#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Configuration module for Echo Lingo backend
Centralizes configuration for VAD and audio processing
"""

import os
from dataclasses import dataclass

@dataclass
class VADConfig:
    """Voice Activity Detection configuration"""
    # VAD aggressiveness (0-3)
    # 0: Least aggressive (more permissive, may include more noise)
    # 1: Slightly aggressive
    # 2: Moderately aggressive (balanced, recommended)
    # 3: Most aggressive (more restrictive, may miss soft speech)
    aggressiveness: int = 2
    
    # Frame duration for VAD processing (milliseconds)
    # Must be 10, 20, or 30 ms for WebRTC VAD
    frame_duration_ms: int = 20
    
    # Minimum pause duration to trigger processing (seconds)
    min_pause_duration: float = 0.5
    
    # Minimum speech segment duration (seconds)
    min_segment_duration: float = 3.0
    
    # Maximum segment duration before forced processing (seconds)
    max_segment_duration: float = 15.0
    
    # Long silence duration for buffer clearing (seconds)
    long_silence_duration: float = 5.0
    
    # Volume threshold for fallback detection (0.0 to 1.0)
    volume_threshold: float = 0.01
    
    @classmethod
    def from_env(cls):
        """Create config from environment variables"""
        return cls(
            aggressiveness=int(os.getenv('VAD_AGGRESSIVENESS', '2')),
            frame_duration_ms=int(os.getenv('VAD_FRAME_DURATION_MS', '20')),
            min_pause_duration=float(os.getenv('VAD_MIN_PAUSE_DURATION', '0.5')),
            min_segment_duration=float(os.getenv('VAD_MIN_SEGMENT_DURATION', '3.0')),
            max_segment_duration=float(os.getenv('VAD_MAX_SEGMENT_DURATION', '15.0')),
            long_silence_duration=float(os.getenv('VAD_LONG_SILENCE_DURATION', '5.0')),
            volume_threshold=float(os.getenv('VAD_VOLUME_THRESHOLD', '0.01'))
        )

@dataclass
class AudioConfig:
    """Audio processing configuration"""
    # Audio parameters
    chunk_size: int = 1024
    sample_rate: int = 16000
    channels: int = 2
    
    # Old fixed duration (being replaced by VAD)
    legacy_record_seconds: float = 2.0
    
    @classmethod
    def from_env(cls):
        """Create config from environment variables"""
        return cls(
            chunk_size=int(os.getenv('AUDIO_CHUNK_SIZE', '1024')),
            sample_rate=int(os.getenv('AUDIO_SAMPLE_RATE', '16000')),
            channels=int(os.getenv('AUDIO_CHANNELS', '2')),
            legacy_record_seconds=float(os.getenv('AUDIO_LEGACY_RECORD_SECONDS', '2.0'))
        )

@dataclass
class AppConfig:
    """Application configuration"""
    vad: VADConfig
    audio: AudioConfig
    
    # Device preferences
    preferred_language: str = None  # 'ja', 'en', or None for auto-detect
    debug_mode: bool = False
    
    @classmethod
    def load(cls):
        """Load configuration from environment or use defaults"""
        return cls(
            vad=VADConfig.from_env(),
            audio=AudioConfig.from_env(),
            preferred_language=os.getenv('PREFERRED_LANGUAGE', None),
            debug_mode=os.getenv('DEBUG_MODE', 'false').lower() == 'true'
        )

# Global config instance
config = AppConfig.load()