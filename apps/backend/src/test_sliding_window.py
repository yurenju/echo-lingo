#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Test script for sliding window audio buffer functionality
"""

import numpy as np
import time
import logging
from audio_buffer import AudioBuffer, AudioSegment
from vad_detector import VADDetector

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def generate_audio_chunks(duration=1.0, sample_rate=16000):
    """Generate test audio chunks"""
    # Generate some test audio (sine wave)
    t = np.linspace(0, duration, int(sample_rate * duration))
    audio = 0.3 * np.sin(2 * np.pi * 440 * t)
    return audio.astype(np.float32)

def test_sliding_window():
    """Test sliding window buffer functionality"""
    print("Testing sliding window audio buffer...\n")
    
    # Initialize components
    sample_rate = 16000
    vad = VADDetector(sample_rate=sample_rate, aggressiveness=2)
    buffer = AudioBuffer(
        sample_rate=sample_rate,
        max_duration=15.0,
        overlap_duration=2.0,
        min_duration=3.0
    )
    
    print("--- Test 1: Basic buffering ---")
    # Add 1 second chunks until we reach minimum duration
    for i in range(4):  # 4 seconds total
        chunk = generate_audio_chunks(1.0, sample_rate)
        buffer.append(chunk)
        duration = buffer.get_duration()
        ready = buffer.is_ready_for_processing()
        print(f"Added 1s chunk {i+1}: buffer duration={duration:.2f}s, ready={ready}")
    
    print("\n--- Test 2: Extract segment with overlap ---")
    segment = buffer.extract_segment(preserve_overlap=True)
    if segment:
        print(f"Extracted segment: duration={segment.duration:.2f}s")
        stats = buffer.get_statistics()
        print(f"Buffer after extraction: duration={buffer.get_duration():.2f}s")
        print(f"Overlap preserved: {stats['overlap_samples']} samples ({stats['overlap_ratio']:.2%})")
    
    print("\n--- Test 3: Maximum buffer size ---")
    # Fill buffer to maximum
    for i in range(20):  # Add more chunks
        chunk = generate_audio_chunks(1.0, sample_rate)
        buffer.append(chunk)
        if buffer.is_at_maximum():
            print(f"Buffer at maximum after {i+1} chunks: {buffer.get_duration():.2f}s")
            break
    
    print("\n--- Test 4: Long silence detection ---")
    # Clear and add silence
    buffer.clear()
    silence = np.zeros(int(sample_rate * 6), dtype=np.float32)  # 6 seconds of silence
    buffer.append(silence)
    
    is_long_silence = buffer.detect_long_silence(vad, silence_threshold=5.0)
    print(f"Long silence detection (6s silence): {is_long_silence}")
    
    # Add mixed audio (speech + silence)
    buffer.clear()
    speech = generate_audio_chunks(2.0, sample_rate)
    silence = np.zeros(int(sample_rate * 4), dtype=np.float32)
    mixed = np.concatenate([speech, silence])
    buffer.append(mixed)
    
    is_long_silence = buffer.detect_long_silence(vad, silence_threshold=3.0)
    print(f"Long silence detection (2s speech + 4s silence): {is_long_silence}")
    
    print("\n--- Test 5: Buffer statistics ---")
    stats = buffer.get_statistics()
    print("Buffer statistics:")
    for key, value in stats.items():
        if isinstance(value, float):
            print(f"  {key}: {value:.2f}")
        else:
            print(f"  {key}: {value}")
    
    print("\nSliding window buffer test completed successfully!")

if __name__ == "__main__":
    test_sliding_window()