#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Test script for VAD functionality
Run this to verify VAD is working correctly
"""

import numpy as np
import logging
from vad_detector import VADDetector

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def generate_test_audio(duration_sec=1.0, sample_rate=16000, frequency=440, amplitude=0.5):
    """Generate test audio signal (sine wave)"""
    t = np.linspace(0, duration_sec, int(sample_rate * duration_sec))
    audio = amplitude * np.sin(2 * np.pi * frequency * t)
    return audio.astype(np.float32)

def generate_silence(duration_sec=1.0, sample_rate=16000):
    """Generate silence"""
    return np.zeros(int(sample_rate * duration_sec), dtype=np.float32)

def test_vad():
    """Test VAD functionality"""
    print("Testing VAD functionality...\n")
    
    # Initialize VAD with different aggressiveness levels
    for aggressiveness in [0, 1, 2, 3]:
        print(f"\n--- Testing with aggressiveness={aggressiveness} ---")
        vad = VADDetector(sample_rate=16000, aggressiveness=aggressiveness)
        
        # Test 1: Pure silence
        silence = generate_silence(1.0)
        is_speech = vad.is_speech(silence[:320], frame_duration_ms=20)  # 20ms frame
        print(f"Silence detection: is_speech={is_speech} (should be False)")
        
        # Test 2: Tone (simulating speech)
        tone = generate_test_audio(1.0, amplitude=0.3)
        is_speech = vad.is_speech(tone[:320], frame_duration_ms=20)
        print(f"Tone detection: is_speech={is_speech} (may vary)")
        
        # Test 3: Mixed audio (tone + silence)
        mixed = np.concatenate([tone[:8000], silence[:8000]])  # 0.5s tone + 0.5s silence
        contains_speech, speech_ratio = vad.process_audio_segment(mixed, frame_duration_ms=20)
        silence_duration = vad.detect_silence_duration(mixed, frame_duration_ms=20)
        print(f"Mixed audio: contains_speech={contains_speech}, speech_ratio={speech_ratio:.2f}, silence_duration={silence_duration:.2f}s")
    
    print("\n--- Testing fallback mode (volume threshold) ---")
    # Force fallback mode by setting vad to None
    vad_fallback = VADDetector(sample_rate=16000, aggressiveness=2)
    vad_fallback.vad = None
    vad_fallback.use_webrtc = False
    
    # Test with volume threshold
    quiet_tone = generate_test_audio(1.0, amplitude=0.005)  # Very quiet
    loud_tone = generate_test_audio(1.0, amplitude=0.5)     # Loud
    
    is_quiet = vad_fallback.is_speech(quiet_tone[:320], frame_duration_ms=20)
    is_loud = vad_fallback.is_speech(loud_tone[:320], frame_duration_ms=20)
    
    print(f"Volume threshold - Quiet tone: is_speech={is_quiet} (should be False)")
    print(f"Volume threshold - Loud tone: is_speech={is_loud} (should be True)")
    
    print("\nVAD test completed successfully!")

if __name__ == "__main__":
    test_vad()