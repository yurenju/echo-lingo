#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Configuration module for Echo Lingo backend
Centralizes configuration for VAD and audio processing
"""

import os
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, Optional

@dataclass
class VADConfig:
    """Voice Activity Detection configuration"""
    # VAD aggressiveness (0-3)
    # 0: Least aggressive (more permissive, may include more noise)
    # 1: Slightly aggressive
    # 2: Moderately aggressive (balanced)
    # 3: Most aggressive (more restrictive, may miss soft speech)
    aggressiveness: int = 1  # Reduced for better context preservation
    
    # Frame duration for VAD processing (milliseconds)
    # Must be 10, 20, or 30 ms for WebRTC VAD
    frame_duration_ms: int = 20
    
    # Minimum pause duration to trigger processing (seconds)
    min_pause_duration: float = 0.9  # Increased to avoid over-segmentation
    
    # Minimum speech segment duration (seconds)
    min_segment_duration: float = 5.0  # Increased for better context
    
    # Maximum segment duration before forced processing (seconds)
    max_segment_duration: float = 20.0  # Increased for longer continuous speech
    
    # Long silence duration for buffer clearing (seconds)
    long_silence_duration: float = 5.0
    
    # Volume threshold for fallback detection (0.0 to 1.0)
    volume_threshold: float = 0.01
    
    @classmethod
    def from_env(cls):
        """Create config from environment variables"""
        return cls(
            aggressiveness=int(os.getenv('VAD_AGGRESSIVENESS', '1')),
            frame_duration_ms=int(os.getenv('VAD_FRAME_DURATION_MS', '20')),
            min_pause_duration=float(os.getenv('VAD_MIN_PAUSE_DURATION', '0.9')),
            min_segment_duration=float(os.getenv('VAD_MIN_SEGMENT_DURATION', '5.0')),
            max_segment_duration=float(os.getenv('VAD_MAX_SEGMENT_DURATION', '20.0')),
            long_silence_duration=float(os.getenv('VAD_LONG_SILENCE_DURATION', '5.0')),
            volume_threshold=float(os.getenv('VAD_VOLUME_THRESHOLD', '0.01'))
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return asdict(self)
    
    def update(self, **kwargs):
        """Update configuration values"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)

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

@dataclass
class TestToolConfig:
    """Configuration for MP3 test tool"""
    # VAD configuration for testing
    vad: VADConfig = field(default_factory=VADConfig)
    
    # Audio configuration
    audio: AudioConfig = field(default_factory=AudioConfig)
    
    # Model configuration
    whisper_model_size: str = "small"  # Whisper model size
    preferred_language: Optional[str] = None  # 'ja', 'en', or None for auto-detect
    
    # Output configuration
    output_format: str = "yaml"  # Output format (yaml, json)
    include_audio_data: bool = False  # Include raw audio data in output
    include_vad_details: bool = True  # Include detailed VAD information
    include_processing_times: bool = True  # Include timing information
    
    # Performance configuration
    use_gpu: bool = True  # Use GPU if available
    batch_size: int = 1  # Batch size for processing
    show_progress: bool = True  # Show progress during processing
    
    # Logging configuration
    log_level: str = "INFO"  # Logging level
    log_to_file: bool = True  # Log to file in addition to console
    
    @classmethod
    def from_args(cls, args: Dict[str, Any]):
        """Create config from command-line arguments
        
        Args:
            args: Dictionary of command-line arguments
            
        Returns:
            TestToolConfig instance
        """
        config = cls()
        
        # Update VAD settings from args
        vad_args = {}
        if 'vad_aggressiveness' in args and args['vad_aggressiveness'] is not None:
            vad_args['aggressiveness'] = args['vad_aggressiveness']
        if 'min_segment_duration' in args and args['min_segment_duration'] is not None:
            vad_args['min_segment_duration'] = args['min_segment_duration']
        if 'max_segment_duration' in args and args['max_segment_duration'] is not None:
            vad_args['max_segment_duration'] = args['max_segment_duration']
        if 'min_pause_duration' in args and args['min_pause_duration'] is not None:
            vad_args['min_pause_duration'] = args['min_pause_duration']
        
        if vad_args:
            config.vad.update(**vad_args)
        
        # Update other settings
        if 'whisper_model' in args and args['whisper_model'] is not None:
            config.whisper_model_size = args['whisper_model']
        if 'language' in args and args['language'] is not None:
            config.preferred_language = args['language']
        if 'no_gpu' in args and args['no_gpu']:
            config.use_gpu = False
        if 'quiet' in args and args['quiet']:
            config.show_progress = False
        if 'verbose' in args and args['verbose']:
            config.log_level = "DEBUG"
        if 'include_audio' in args and args['include_audio']:
            config.include_audio_data = True
        
        return config
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            'vad': self.vad.to_dict(),
            'audio': asdict(self.audio),
            'whisper_model_size': self.whisper_model_size,
            'preferred_language': self.preferred_language,
            'output_format': self.output_format,
            'include_vad_details': self.include_vad_details,
            'include_processing_times': self.include_processing_times,
            'use_gpu': self.use_gpu,
            'show_progress': self.show_progress,
            'log_level': self.log_level
        }

@dataclass
class YAMLOutputConfig:
    """Configuration for YAML output formatting"""
    # Field selection
    include_metadata: bool = True
    include_segments: bool = True
    include_statistics: bool = True
    
    # Segment fields
    segment_fields: list = field(default_factory=lambda: [
        'id', 'start_time', 'end_time', 'duration',
        'vad_info', 'transcription', 'translation',
        'processing_time_ms'
    ])
    
    # Metadata fields
    metadata_fields: list = field(default_factory=lambda: [
        'timestamp', 'input_file', 'duration', 'sample_rate',
        'vad_parameters', 'model_info'
    ])
    
    # Statistics fields
    statistics_fields: list = field(default_factory=lambda: [
        'total_segments', 'total_duration', 'processing_time',
        'average_confidence', 'processing_speed'
    ])
    
    # Formatting options
    float_precision: int = 2  # Decimal places for float values
    indent: int = 2  # YAML indentation
    sort_keys: bool = False  # Sort dictionary keys
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return asdict(self)

# Global config instance for backward compatibility
config = AppConfig.load()