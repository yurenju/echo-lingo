#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Test script for dynamic audio processing with VAD integration
"""

import numpy as np
import time
import logging
from vad_detector import VADDetector
from audio_buffer import AudioBuffer
from config import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def simulate_speech_patterns():
    """Simulate different speech patterns for testing"""
    sample_rate = 16000
    patterns = []
    
    # Pattern 1: Short sentence with pause
    speech1 = np.random.randn(int(sample_rate * 2.5)) * 0.3  # 2.5s speech
    pause1 = np.zeros(int(sample_rate * 0.8))  # 0.8s pause
    pattern1 = np.concatenate([speech1, pause1])
    patterns.append(("Short sentence with pause", pattern1))
    
    # Pattern 2: Long continuous speech
    speech2 = np.random.randn(int(sample_rate * 8)) * 0.3  # 8s continuous speech
    pause2 = np.zeros(int(sample_rate * 0.2))  # 0.2s brief pause
    pattern2 = np.concatenate([speech2, pause2])
    patterns.append(("Long continuous speech", pattern2))
    
    # Pattern 3: Multiple short segments
    segments = []
    for i in range(3):
        segments.append(np.random.randn(int(sample_rate * 1.5)) * 0.3)  # 1.5s speech
        segments.append(np.zeros(int(sample_rate * 0.4)))  # 0.4s pause
    pattern3 = np.concatenate(segments)
    patterns.append(("Multiple short segments", pattern3))
    
    # Pattern 4: Speech approaching max duration
    speech4 = np.random.randn(int(sample_rate * 14)) * 0.3  # 14s speech
    pause4 = np.zeros(int(sample_rate * 0.5))  # 0.5s pause
    pattern4 = np.concatenate([speech4, pause4])
    patterns.append(("Near maximum duration", pattern4))
    
    return patterns

def test_processing_decisions():
    """Test audio processing decision logic"""
    print("Testing dynamic audio processing decisions...\n")
    
    # Initialize components
    sample_rate = 16000
    vad = VADDetector(sample_rate=sample_rate, aggressiveness=2)
    
    # Test patterns
    patterns = simulate_speech_patterns()
    
    for name, audio_data in patterns:
        print(f"\n--- Testing: {name} ---")
        duration = len(audio_data) / sample_rate
        print(f"Audio duration: {duration:.2f}s")
        
        # Analyze with VAD
        contains_speech, speech_ratio = vad.process_audio_segment(audio_data, frame_duration_ms=20)
        silence_duration = vad.detect_silence_duration(audio_data, frame_duration_ms=20)
        
        print(f"Speech detected: {contains_speech}")
        print(f"Speech ratio: {speech_ratio:.2%}")
        print(f"Trailing silence: {silence_duration:.2f}s")
        
        # Simulate processing decision
        should_process = evaluate_processing_decision(
            duration, contains_speech, speech_ratio, silence_duration
        )
        print(f"Should process: {should_process[0]} (reason: {should_process[1]})")

def evaluate_processing_decision(duration, contains_speech, speech_ratio, silence_duration):
    """Evaluate whether to process based on parameters"""
    # Similar logic to should_process_audio method
    if not contains_speech:
        return False, "no_speech"
    
    if duration >= config.vad.max_segment_duration:
        return True, "max_duration"
    
    if duration >= config.vad.min_segment_duration:
        if silence_duration >= config.vad.min_pause_duration:
            return True, "pause_detected"
        
        if speech_ratio > 0.4 and silence_duration >= 0.3:
            return True, "sentence_complete"
    
    if duration >= 5.0:
        if speech_ratio > 0.3 and silence_duration >= 0.2:
            return True, "speech_segment_complete"
        
        if speech_ratio > 0.6:
            return True, "high_speech_content"
    
    if duration >= 10.0 and silence_duration >= 0.1:
        return True, "long_segment_with_pause"
    
    return False, "continue_buffering"

def test_buffer_with_vad():
    """Test buffer integration with VAD decisions"""
    print("\n\n--- Testing Buffer + VAD Integration ---")
    
    sample_rate = 16000
    vad = VADDetector(sample_rate=sample_rate, aggressiveness=2)
    buffer = AudioBuffer(
        sample_rate=sample_rate,
        max_duration=15.0,
        overlap_duration=2.0,
        min_duration=3.0
    )
    
    # Simulate real-time audio input
    print("\nSimulating real-time audio input...")
    
    # Add chunks progressively
    chunk_duration = 0.5  # 500ms chunks
    for i in range(10):  # 5 seconds total
        # Alternate between speech and varying silence
        if i < 6:  # First 3 seconds: speech
            chunk = np.random.randn(int(sample_rate * chunk_duration)) * 0.3
            chunk_type = "speech"
        elif i == 6:  # Brief pause
            chunk = np.zeros(int(sample_rate * chunk_duration))
            chunk_type = "pause"
        else:  # More speech
            chunk = np.random.randn(int(sample_rate * chunk_duration)) * 0.2
            chunk_type = "speech"
        
        buffer.append(chunk)
        current_duration = buffer.get_duration()
        
        # Check processing decision
        buffer_data = buffer.get_buffer_with_context()
        contains_speech, speech_ratio = vad.process_audio_segment(buffer_data, frame_duration_ms=20)
        silence_duration = vad.detect_silence_duration(buffer_data, frame_duration_ms=20)
        
        should_process = evaluate_processing_decision(
            current_duration, contains_speech, speech_ratio, silence_duration
        )
        
        print(f"Chunk {i+1}: {chunk_type}, buffer={current_duration:.2f}s, "
              f"speech_ratio={speech_ratio:.2%}, process={should_process[0]} ({should_process[1]})")
        
        if should_process[0]:
            segment = buffer.extract_segment(preserve_overlap=True)
            if segment:
                print(f"  -> Extracted segment: {segment.duration:.2f}s, "
                      f"overlap preserved: {buffer.get_duration():.2f}s")
    
    print("\nDynamic processing test completed successfully!")

if __name__ == "__main__":
    test_processing_decisions()
    test_buffer_with_vad()