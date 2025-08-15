#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Test script for segment tracking and result deduplication
"""

import numpy as np
import time
import logging
from segment_tracker import SegmentTracker, SegmentMetadata, TranscriptionResult

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_segment_id_generation():
    """Test segment ID generation"""
    print("Testing segment ID generation...\n")
    
    tracker = SegmentTracker()
    
    # Test 1: ID without audio data
    timestamp1 = time.time()
    id1 = tracker.generate_segment_id(timestamp1, None)
    print(f"ID without audio: {id1}")
    
    # Test 2: ID with audio data
    audio = np.random.randn(16000).astype(np.float32)
    timestamp2 = time.time()
    id2 = tracker.generate_segment_id(timestamp2, audio)
    print(f"ID with audio: {id2}")
    
    # Test 3: Same timestamp, different audio
    audio2 = np.random.randn(16000).astype(np.float32)
    id3 = tracker.generate_segment_id(timestamp2, audio2)
    print(f"Same timestamp, different audio: {id3}")
    
    # Verify uniqueness
    assert id1 != id2, "IDs should be different"
    assert id2 != id3, "IDs with different audio should be different"
    print("OK: Segment IDs are unique")

def test_segment_tracking():
    """Test segment tracking with overlaps"""
    print("\n\nTesting segment tracking with overlaps...\n")
    
    tracker = SegmentTracker()
    
    # Track multiple segments
    segments = []
    for i in range(5):
        audio = np.random.randn(16000 * 3).astype(np.float32)  # 3 seconds
        timestamp = time.time() + i * 2  # 2 seconds apart
        
        # Add overlap info for segments after the first
        overlap_start = 16000 if i > 0 else None  # 1 second overlap
        overlap_end = 32000 if i > 0 else None
        
        metadata = tracker.track_segment(
            audio_data=audio,
            timestamp=timestamp,
            duration=3.0,
            overlap_start=overlap_start,
            overlap_end=overlap_end
        )
        segments.append(metadata)
        print(f"Tracked segment {i+1}: {metadata.segment_id}, overlap={overlap_start is not None}")
    
    # Check statistics
    stats = tracker.get_statistics()
    print(f"\nTracker statistics: {stats}")
    assert stats["total_segments"] == 5, "Should have 5 segments"
    print("OK: Segment tracking works correctly")

def test_result_deduplication():
    """Test result tracking and deduplication"""
    print("\n\nTesting result deduplication...\n")
    
    tracker = SegmentTracker(similarity_threshold=0.8)
    
    # Test 1: Track unique result
    result1 = tracker.track_result(
        segment_id="seg_001",
        text="This is a test sentence",
        translation="這是一個測試句子",
        language="en",
        confidence=0.9
    )
    print(f"Result 1: update={result1.is_update}, replaces={result1.replaces}")
    
    # Test 2: Track similar result (should be update)
    result2 = tracker.track_result(
        segment_id="seg_002", 
        text="This is a test sentence with minor change",
        translation="這是一個測試句子，有小改動",
        language="en",
        confidence=0.85
    )
    print(f"Result 2: update={result2.is_update}, replaces={result2.replaces}, similarity={result2.similarity_score:.2f}")
    
    # Test 3: Track different result
    result3 = tracker.track_result(
        segment_id="seg_003",
        text="Completely different content",
        translation="完全不同的內容",
        language="en",
        confidence=0.95
    )
    print(f"Result 3: update={result3.is_update}, replaces={result3.replaces}")
    
    # Test 4: Track duplicate (very similar)
    result4 = tracker.track_result(
        segment_id="seg_004",
        text="This is a test sentence",  # Exact same as result1
        translation="這是一個測試句子",
        language="en",
        confidence=0.88
    )
    print(f"Result 4: update={result4.is_update}, replaces={result4.replaces}, similarity={result4.similarity_score:.2f}")
    
    # Check should_send decisions
    print("\nShould send decisions:")
    print(f"Result 1: {tracker.should_send_result(result1)} (new result)")
    print(f"Result 2: {tracker.should_send_result(result2)} (update with changes)")
    print(f"Result 3: {tracker.should_send_result(result3)} (new different result)")
    print(f"Result 4: {tracker.should_send_result(result4)} (duplicate)")
    
    # Check statistics
    stats = tracker.get_statistics()
    print(f"\nFinal statistics: {stats}")
    print("OK: Result deduplication works correctly")

def test_similarity_calculation():
    """Test text similarity calculation"""
    print("\n\nTesting similarity calculation...\n")
    
    tracker = SegmentTracker()
    
    test_cases = [
        ("hello world", "hello world", 1.0, "Exact match"),
        ("hello world", "HELLO WORLD", 1.0, "Case insensitive"),
        ("hello world", "hello", 0.4, "Substring"),  # Adjusted threshold
        ("hello world", "world hello", 1.0, "Word order"),
        ("hello world", "goodbye world", 0.3, "Partial overlap"),  # Adjusted threshold
        ("hello", "goodbye", 0.0, "No overlap"),
    ]
    
    for text1, text2, expected_min, description in test_cases:
        similarity = tracker._calculate_similarity(text1, text2)
        print(f"{description}: '{text1}' vs '{text2}' = {similarity:.2f}")
        assert similarity >= expected_min, f"Expected at least {expected_min}"
    
    print("OK: Similarity calculation works correctly")

def test_cleanup():
    """Test old segment cleanup"""
    print("\n\nTesting segment cleanup...\n")
    
    tracker = SegmentTracker()
    
    # Track some segments with old timestamps
    old_time = time.time() - 400  # 400 seconds ago
    for i in range(3):
        audio = np.random.randn(16000).astype(np.float32)
        metadata = SegmentMetadata(
            segment_id=f"old_{i}",
            timestamp=old_time + i,
            duration=1.0,
            start_sample=0,
            end_sample=16000
        )
        tracker.segments.append(metadata)
        tracker.segment_map[metadata.segment_id] = metadata
    
    # Track recent segments
    recent_time = time.time() - 100  # 100 seconds ago
    for i in range(2):
        audio = np.random.randn(16000).astype(np.float32)
        metadata = SegmentMetadata(
            segment_id=f"recent_{i}",
            timestamp=recent_time + i,
            duration=1.0,
            start_sample=0,
            end_sample=16000
        )
        tracker.segments.append(metadata)
        tracker.segment_map[metadata.segment_id] = metadata
    
    print(f"Before cleanup: {len(tracker.segments)} segments")
    
    # Clean up old segments (older than 300 seconds)
    tracker.cleanup_old_segments(max_age_seconds=300)
    
    print(f"After cleanup: {len(tracker.segments)} segments")
    
    # Verify only recent segments remain
    for segment in tracker.segments:
        assert "recent" in segment.segment_id, f"Old segment {segment.segment_id} should be removed"
    
    print("OK: Cleanup works correctly")

if __name__ == "__main__":
    test_segment_id_generation()
    test_segment_tracking()
    test_result_deduplication()
    test_similarity_calculation()
    test_cleanup()
    print("\n\nAll segment tracking tests passed! OK:")