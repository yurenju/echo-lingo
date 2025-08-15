#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Voice Activity Detection (VAD) module
Provides voice activity detection using WebRTC VAD with fallback to volume threshold
"""

import logging
import numpy as np
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

class VADDetector:
    """Voice Activity Detection with WebRTC VAD and fallback support"""
    
    def __init__(self, sample_rate: int = 16000, aggressiveness: int = 2):
        """Initialize VAD detector
        
        Args:
            sample_rate: Audio sample rate (8000, 16000, 32000, or 48000 Hz)
            aggressiveness: VAD aggressiveness level (0-3)
                0: Least aggressive (more permissive)
                1: Slightly aggressive
                2: Moderately aggressive (balanced)
                3: Most aggressive (more restrictive)
        """
        self.sample_rate = sample_rate
        self.aggressiveness = aggressiveness
        self.vad = None
        self.use_webrtc = False
        
        # Volume threshold fallback parameters
        self.volume_threshold = 0.01  # Adjustable threshold
        self.silence_duration = 0  # Track silence duration
        
        # Try to initialize WebRTC VAD
        try:
            import webrtcvad
            self.vad = webrtcvad.Vad(aggressiveness)
            self.use_webrtc = True
            logger.info(f"WebRTC VAD initialized with aggressiveness={aggressiveness}")
        except ImportError:
            logger.warning("WebRTC VAD not available, falling back to volume threshold detection")
        except Exception as e:
            logger.error(f"Failed to initialize WebRTC VAD: {e}, falling back to volume threshold")
    
    def set_aggressiveness(self, aggressiveness: int):
        """Adjust VAD aggressiveness (0-3)"""
        if self.use_webrtc and self.vad:
            try:
                self.vad.set_mode(aggressiveness)
                self.aggressiveness = aggressiveness
                logger.info(f"VAD aggressiveness set to {aggressiveness}")
            except Exception as e:
                logger.error(f"Failed to set VAD aggressiveness: {e}")
        else:
            # For volume threshold, adjust the threshold based on aggressiveness
            self.volume_threshold = 0.005 + (aggressiveness * 0.005)  # 0.005 to 0.02
            logger.info(f"Volume threshold adjusted to {self.volume_threshold}")
    
    def is_speech(self, audio_frame: np.ndarray, frame_duration_ms: int = 20) -> bool:
        """Check if audio frame contains speech
        
        Args:
            audio_frame: Audio data as numpy array (float32 or int16)
            frame_duration_ms: Frame duration in milliseconds (10, 20, or 30)
        
        Returns:
            True if speech is detected, False otherwise
        """
        if self.use_webrtc and self.vad:
            return self._webrtc_is_speech(audio_frame, frame_duration_ms)
        else:
            return self._volume_is_speech(audio_frame)
    
    def _webrtc_is_speech(self, audio_frame: np.ndarray, frame_duration_ms: int) -> bool:
        """Use WebRTC VAD to detect speech"""
        try:
            # Convert to int16 if needed
            if audio_frame.dtype == np.float32:
                audio_int16 = (audio_frame * 32767).astype(np.int16)
            else:
                audio_int16 = audio_frame.astype(np.int16)
            
            # WebRTC VAD expects bytes
            audio_bytes = audio_int16.tobytes()
            
            # Check if frame size matches expected duration
            expected_samples = int(self.sample_rate * frame_duration_ms / 1000)
            if len(audio_int16) != expected_samples:
                # Pad or truncate to expected size
                if len(audio_int16) < expected_samples:
                    audio_int16 = np.pad(audio_int16, (0, expected_samples - len(audio_int16)))
                else:
                    audio_int16 = audio_int16[:expected_samples]
                audio_bytes = audio_int16.tobytes()
            
            return self.vad.is_speech(audio_bytes, self.sample_rate)
            
        except Exception as e:
            logger.error(f"WebRTC VAD error: {e}, falling back to volume threshold")
            return self._volume_is_speech(audio_frame)
    
    def _volume_is_speech(self, audio_frame: np.ndarray) -> bool:
        """Fallback: Use volume threshold to detect speech"""
        # Calculate RMS (Root Mean Square) volume
        if audio_frame.dtype == np.int16:
            audio_float = audio_frame.astype(np.float32) / 32768.0
        else:
            audio_float = audio_frame
        
        rms = np.sqrt(np.mean(audio_float ** 2))
        return rms > self.volume_threshold
    
    def process_audio_segment(self, audio_data: np.ndarray, frame_duration_ms: int = 20) -> Tuple[bool, float]:
        """Process longer audio segment and return speech detection results
        
        Args:
            audio_data: Audio data as numpy array
            frame_duration_ms: Frame duration for VAD processing
        
        Returns:
            Tuple of (contains_speech, speech_ratio)
                contains_speech: True if any speech detected
                speech_ratio: Ratio of frames containing speech (0.0 to 1.0)
        """
        frame_size = int(self.sample_rate * frame_duration_ms / 1000)
        num_frames = len(audio_data) // frame_size
        
        if num_frames == 0:
            return False, 0.0
        
        speech_frames = 0
        for i in range(num_frames):
            start = i * frame_size
            end = start + frame_size
            frame = audio_data[start:end]
            
            if self.is_speech(frame, frame_duration_ms):
                speech_frames += 1
        
        speech_ratio = speech_frames / num_frames
        contains_speech = speech_ratio > 0.1  # At least 10% speech frames
        
        return contains_speech, speech_ratio
    
    def detect_silence_duration(self, audio_data: np.ndarray, frame_duration_ms: int = 20) -> float:
        """Detect duration of silence at the end of audio segment
        
        Args:
            audio_data: Audio data as numpy array
            frame_duration_ms: Frame duration for VAD processing
        
        Returns:
            Duration of silence in seconds
        """
        frame_size = int(self.sample_rate * frame_duration_ms / 1000)
        num_frames = len(audio_data) // frame_size
        
        if num_frames == 0:
            return 0.0
        
        # Check frames from the end backwards
        silence_frames = 0
        for i in range(num_frames - 1, -1, -1):
            start = i * frame_size
            end = start + frame_size
            frame = audio_data[start:end]
            
            if not self.is_speech(frame, frame_duration_ms):
                silence_frames += 1
            else:
                break
        
        silence_duration = silence_frames * frame_duration_ms / 1000.0
        return silence_duration