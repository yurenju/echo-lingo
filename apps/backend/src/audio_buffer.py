#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Audio buffer module for sliding window audio processing
Manages dynamic audio buffering with overlap for context preservation
"""

import numpy as np
import time
import logging
from typing import Optional, Tuple, List
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class AudioSegment:
    """Represents a segment of audio with metadata"""
    data: np.ndarray
    timestamp: float
    duration: float
    sample_rate: int
    segment_id: Optional[str] = None  # Unique segment identifier
    
    def __post_init__(self):
        """Calculate duration from data if not provided"""
        if self.duration == 0 and self.sample_rate > 0:
            self.duration = len(self.data) / self.sample_rate

class AudioBuffer:
    """Sliding window audio buffer with overlap management"""
    
    def __init__(self, 
                 sample_rate: int = 16000,
                 max_duration: float = 15.0,
                 overlap_duration: float = 2.0,
                 min_duration: float = 3.0):
        """Initialize audio buffer
        
        Args:
            sample_rate: Audio sample rate in Hz
            max_duration: Maximum buffer duration in seconds
            overlap_duration: Duration to preserve for context (1.5-3 seconds)
            min_duration: Minimum duration before allowing processing
        """
        self.sample_rate = sample_rate
        self.max_duration = max_duration
        self.overlap_duration = overlap_duration
        self.min_duration = min_duration
        
        # Buffer storage
        self.buffer = np.array([], dtype=np.float32)
        self.buffer_start_time = time.time()
        
        # Overlap buffer for context preservation
        self.overlap_buffer = np.array([], dtype=np.float32)
        
        # Statistics
        self.total_samples_processed = 0
        self.segments_processed = 0
        
        logger.info(f"AudioBuffer initialized: max={max_duration}s, overlap={overlap_duration}s, min={min_duration}s")
    
    def append(self, audio_data: np.ndarray) -> None:
        """Append audio data to buffer
        
        Args:
            audio_data: Audio data to append (float32)
        """
        # Convert to float32 if needed
        if audio_data.dtype != np.float32:
            if audio_data.dtype == np.int16:
                audio_data = audio_data.astype(np.float32) / 32768.0
            else:
                audio_data = audio_data.astype(np.float32)
        
        # Append to buffer
        self.buffer = np.concatenate([self.buffer, audio_data])
        
        # Check if buffer exceeds maximum duration
        max_samples = int(self.max_duration * self.sample_rate)
        if len(self.buffer) > max_samples:
            # Trim buffer to maximum size
            excess = len(self.buffer) - max_samples
            self.buffer = self.buffer[excess:]
            logger.warning(f"Buffer exceeded max duration, trimmed {excess} samples")
    
    def get_duration(self) -> float:
        """Get current buffer duration in seconds"""
        return len(self.buffer) / self.sample_rate
    
    def is_ready_for_processing(self) -> bool:
        """Check if buffer has enough data for processing"""
        return self.get_duration() >= self.min_duration
    
    def is_at_maximum(self) -> bool:
        """Check if buffer is at or near maximum capacity"""
        return self.get_duration() >= (self.max_duration * 0.95)  # 95% of max
    
    def extract_segment(self, preserve_overlap: bool = True) -> Optional[AudioSegment]:
        """Extract audio segment for processing
        
        Args:
            preserve_overlap: Whether to preserve overlap for next segment
        
        Returns:
            AudioSegment or None if buffer is too small
        """
        if not self.is_ready_for_processing():
            return None
        
        # Create segment from current buffer
        segment = AudioSegment(
            data=self.buffer.copy(),
            timestamp=self.buffer_start_time,
            duration=self.get_duration(),
            sample_rate=self.sample_rate
        )
        
        # Update statistics
        self.total_samples_processed += len(self.buffer)
        self.segments_processed += 1
        
        # Handle overlap for next segment
        if preserve_overlap and self.overlap_duration > 0:
            overlap_samples = int(self.overlap_duration * self.sample_rate)
            if len(self.buffer) > overlap_samples:
                # Keep last N seconds as overlap
                self.overlap_buffer = self.buffer[-overlap_samples:].copy()
                # Start new buffer with overlap
                self.buffer = self.overlap_buffer.copy()
                logger.info(f"Preserved {self.overlap_duration}s overlap ({overlap_samples} samples)")
            else:
                # Buffer is smaller than overlap, keep it all
                self.overlap_buffer = self.buffer.copy()
                self.buffer = self.overlap_buffer.copy()
        else:
            # No overlap, clear buffer
            self.buffer = np.array([], dtype=np.float32)
            self.overlap_buffer = np.array([], dtype=np.float32)
        
        # Update buffer start time
        self.buffer_start_time = time.time()
        
        return segment
    
    def clear(self, preserve_overlap: bool = False) -> None:
        """Clear the buffer
        
        Args:
            preserve_overlap: Whether to keep overlap buffer
        """
        if preserve_overlap and len(self.overlap_buffer) > 0:
            self.buffer = self.overlap_buffer.copy()
            logger.info(f"Buffer cleared, preserved {len(self.overlap_buffer)} overlap samples")
        else:
            self.buffer = np.array([], dtype=np.float32)
            self.overlap_buffer = np.array([], dtype=np.float32)
            logger.info("Buffer completely cleared")
        
        self.buffer_start_time = time.time()
    
    def get_buffer_with_context(self) -> np.ndarray:
        """Get current buffer including any overlap context
        
        Returns:
            Complete buffer with context
        """
        return self.buffer.copy()
    
    def get_overlap_ratio(self) -> float:
        """Get ratio of overlap to total buffer
        
        Returns:
            Ratio between 0.0 and 1.0
        """
        if len(self.buffer) == 0:
            return 0.0
        return len(self.overlap_buffer) / len(self.buffer)
    
    def get_statistics(self) -> dict:
        """Get buffer statistics
        
        Returns:
            Dictionary with buffer stats
        """
        return {
            "current_duration": self.get_duration(),
            "current_samples": len(self.buffer),
            "overlap_samples": len(self.overlap_buffer),
            "overlap_ratio": self.get_overlap_ratio(),
            "total_samples_processed": self.total_samples_processed,
            "segments_processed": self.segments_processed,
            "buffer_usage": self.get_duration() / self.max_duration if self.max_duration > 0 else 0
        }
    
    def detect_long_silence(self, vad_detector, silence_threshold: float = 5.0) -> bool:
        """Detect if buffer contains long silence
        
        Args:
            vad_detector: VAD detector instance
            silence_threshold: Duration of silence to detect (seconds)
        
        Returns:
            True if long silence detected
        """
        if len(self.buffer) < self.sample_rate * silence_threshold:
            return False
        
        # Check last N seconds for silence
        check_samples = int(silence_threshold * self.sample_rate)
        check_buffer = self.buffer[-check_samples:]
        
        # Use VAD to check for speech
        contains_speech, speech_ratio = vad_detector.process_audio_segment(
            check_buffer, 
            frame_duration_ms=20
        )
        
        # If very low speech ratio, consider it long silence
        is_long_silence = speech_ratio < 0.05  # Less than 5% speech
        
        if is_long_silence:
            logger.info(f"Long silence detected: {silence_threshold}s with speech_ratio={speech_ratio:.2f}")
        
        return is_long_silence