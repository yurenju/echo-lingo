#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Segment tracking module for audio segments and result updates
Manages segment IDs, overlap detection, and result deduplication
"""

import hashlib
import time
import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from collections import deque
import numpy as np

logger = logging.getLogger(__name__)

@dataclass
class SegmentMetadata:
    """Metadata for an audio segment"""
    segment_id: str
    timestamp: float
    duration: float
    start_sample: int
    end_sample: int
    overlap_start: Optional[int] = None
    overlap_end: Optional[int] = None
    audio_hash: Optional[str] = None
    
@dataclass
class TranscriptionResult:
    """Transcription result with tracking info"""
    segment_id: str
    text: str
    translation: str
    language: str
    timestamp: float
    duration: float
    confidence: float
    replaces: Optional[str] = None  # ID of segment this replaces
    is_update: bool = False
    similarity_score: float = 0.0

class SegmentTracker:
    """Tracks audio segments and manages result updates"""
    
    def __init__(self, max_history: int = 50, similarity_threshold: float = 0.8):
        """Initialize segment tracker
        
        Args:
            max_history: Maximum number of segments to track
            similarity_threshold: Threshold for considering results similar
        """
        self.max_history = max_history
        self.similarity_threshold = similarity_threshold
        
        # Track segments and results
        self.segments: deque = deque(maxlen=max_history)
        self.results: deque = deque(maxlen=max_history)
        self.segment_map: Dict[str, SegmentMetadata] = {}
        self.result_map: Dict[str, TranscriptionResult] = {}
        
        # Track overlapping segments
        self.overlap_map: Dict[str, List[str]] = {}  # segment_id -> [overlapping_ids]
        
        # Statistics
        self.total_segments = 0
        self.total_updates = 0
        self.total_duplicates = 0
        
        logger.info(f"SegmentTracker initialized with max_history={max_history}")
    
    def generate_segment_id(self, timestamp: float, audio_data: Optional[np.ndarray] = None) -> str:
        """Generate unique segment ID
        
        Args:
            timestamp: Segment timestamp
            audio_data: Optional audio data for hash
            
        Returns:
            Unique segment ID
        """
        # Base ID from timestamp
        base_id = f"{int(timestamp * 1000)}"
        
        # Add audio hash if provided
        if audio_data is not None and len(audio_data) > 0:
            # Sample audio for hashing (don't hash entire array for performance)
            sample_size = min(1000, len(audio_data))
            sample_indices = np.linspace(0, len(audio_data)-1, sample_size, dtype=int)
            audio_sample = audio_data[sample_indices]
            
            # Create hash
            hash_obj = hashlib.md5()
            hash_obj.update(audio_sample.tobytes())
            audio_hash = hash_obj.hexdigest()[:8]
            
            segment_id = f"seg_{base_id}_{audio_hash}"
        else:
            segment_id = f"seg_{base_id}"
        
        return segment_id
    
    def track_segment(self, 
                     audio_data: np.ndarray,
                     timestamp: float,
                     duration: float,
                     overlap_start: Optional[int] = None,
                     overlap_end: Optional[int] = None) -> SegmentMetadata:
        """Track a new audio segment
        
        Args:
            audio_data: Audio data array
            timestamp: Segment start timestamp
            duration: Segment duration in seconds
            overlap_start: Start index of overlap region
            overlap_end: End index of overlap region
            
        Returns:
            SegmentMetadata for tracked segment
        """
        # Generate segment ID
        segment_id = self.generate_segment_id(timestamp, audio_data)
        
        # Calculate audio hash for deduplication
        audio_hash = None
        if len(audio_data) > 0:
            hash_obj = hashlib.md5()
            # Hash a sample of the audio
            sample_size = min(5000, len(audio_data))
            sample_indices = np.linspace(0, len(audio_data)-1, sample_size, dtype=int)
            hash_obj.update(audio_data[sample_indices].tobytes())
            audio_hash = hash_obj.hexdigest()
        
        # Create metadata
        metadata = SegmentMetadata(
            segment_id=segment_id,
            timestamp=timestamp,
            duration=duration,
            start_sample=0,
            end_sample=len(audio_data),
            overlap_start=overlap_start,
            overlap_end=overlap_end,
            audio_hash=audio_hash
        )
        
        # Track segment
        self.segments.append(metadata)
        self.segment_map[segment_id] = metadata
        self.total_segments += 1
        
        # Check for overlaps with recent segments
        self._detect_overlaps(metadata)
        
        logger.debug(f"Tracked segment {segment_id}: duration={duration:.2f}s, overlap={overlap_start is not None}")
        
        return metadata
    
    def _detect_overlaps(self, new_segment: SegmentMetadata):
        """Detect overlapping segments
        
        Args:
            new_segment: Newly added segment
        """
        if new_segment.overlap_start is None:
            return
        
        # Check recent segments for overlaps
        overlapping_ids = []
        for segment in list(self.segments)[-10:]:  # Check last 10 segments
            if segment.segment_id == new_segment.segment_id:
                continue
            
            # Simple overlap detection based on timing
            time_diff = abs(new_segment.timestamp - segment.timestamp)
            if time_diff < 3.0:  # Within 3 seconds
                overlapping_ids.append(segment.segment_id)
        
        if overlapping_ids:
            self.overlap_map[new_segment.segment_id] = overlapping_ids
            logger.debug(f"Segment {new_segment.segment_id} overlaps with {overlapping_ids}")
    
    def track_result(self,
                    segment_id: str,
                    text: str,
                    translation: str,
                    language: str,
                    confidence: float = 0.0) -> TranscriptionResult:
        """Track transcription result
        
        Args:
            segment_id: Associated segment ID
            text: Transcribed text
            translation: Translated text
            language: Detected language
            confidence: Confidence score
            
        Returns:
            TranscriptionResult with tracking info
        """
        timestamp = time.time()
        duration = 0.0
        
        # Get segment metadata if available
        if segment_id in self.segment_map:
            metadata = self.segment_map[segment_id]
            timestamp = metadata.timestamp
            duration = metadata.duration
        
        # Check for similar recent results
        replaces, is_update, similarity = self._find_similar_result(text, translation)
        
        # Create result
        result = TranscriptionResult(
            segment_id=segment_id,
            text=text,
            translation=translation,
            language=language,
            timestamp=timestamp,
            duration=duration,
            confidence=confidence,
            replaces=replaces,
            is_update=is_update,
            similarity_score=similarity
        )
        
        # Track result
        self.results.append(result)
        self.result_map[segment_id] = result
        
        if is_update:
            self.total_updates += 1
            logger.debug(f"Result {segment_id} updates {replaces} (similarity={similarity:.2f})")
        
        if similarity >= 0.95:  # Very similar, likely duplicate
            self.total_duplicates += 1
            logger.debug(f"Duplicate result detected: {segment_id}")
        
        return result
    
    def _find_similar_result(self, text: str, translation: str) -> Tuple[Optional[str], bool, float]:
        """Find similar recent results
        
        Args:
            text: New transcribed text
            translation: New translated text
            
        Returns:
            Tuple of (replaced_id, is_update, similarity_score)
        """
        if not self.results:
            return None, False, 0.0
        
        # Check recent results
        best_match = None
        best_similarity = 0.0
        
        for result in list(self.results)[-10:]:  # Check last 10 results
            # Calculate similarity
            text_similarity = self._calculate_similarity(text, result.text)
            trans_similarity = self._calculate_similarity(translation, result.translation)
            
            # Average similarity
            similarity = (text_similarity + trans_similarity) / 2
            
            if similarity > best_similarity:
                best_similarity = similarity
                best_match = result.segment_id
        
        # Determine if this is an update
        is_update = best_similarity >= self.similarity_threshold
        replaces = best_match if is_update else None
        
        return replaces, is_update, best_similarity
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """Calculate text similarity using simple metrics
        
        Args:
            text1: First text
            text2: Second text
            
        Returns:
            Similarity score (0.0 to 1.0)
        """
        if not text1 or not text2:
            return 0.0
        
        # Normalize texts
        text1 = text1.lower().strip()
        text2 = text2.lower().strip()
        
        if text1 == text2:
            return 1.0
        
        # Check if one is substring of another
        if text1 in text2 or text2 in text1:
            shorter = min(len(text1), len(text2))
            longer = max(len(text1), len(text2))
            return shorter / longer
        
        # Simple word overlap
        words1 = set(text1.split())
        words2 = set(text2.split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(intersection) / len(union) if union else 0.0
    
    def should_send_result(self, result: TranscriptionResult) -> bool:
        """Determine if result should be sent to client
        
        Args:
            result: Transcription result
            
        Returns:
            True if result should be sent
        """
        # Always send if confidence is high
        if result.confidence >= 0.7:
            return True
        
        # Don't send near-duplicates
        if result.similarity_score >= 0.95:
            return False
        
        # Send updates if they're significantly different
        if result.is_update and result.similarity_score < 0.9:
            return True
        
        # Send if it's a new result
        if not result.is_update:
            return True
        
        return False
    
    def get_statistics(self) -> Dict:
        """Get tracking statistics
        
        Returns:
            Dictionary of statistics
        """
        return {
            "total_segments": self.total_segments,
            "total_updates": self.total_updates,
            "total_duplicates": self.total_duplicates,
            "active_segments": len(self.segments),
            "active_results": len(self.results),
            "overlap_segments": len(self.overlap_map)
        }
    
    def cleanup_old_segments(self, max_age_seconds: float = 300):
        """Clean up old segments and results
        
        Args:
            max_age_seconds: Maximum age in seconds
        """
        current_time = time.time()
        
        # Clean up old segments
        old_segments = []
        new_segments = deque(maxlen=self.max_history)
        
        for segment in self.segments:
            if current_time - segment.timestamp > max_age_seconds:
                old_segments.append(segment.segment_id)
                if segment.segment_id in self.segment_map:
                    del self.segment_map[segment.segment_id]
            else:
                new_segments.append(segment)
        
        self.segments = new_segments
        
        # Clean up old results
        old_results = []
        new_results = deque(maxlen=self.max_history)
        
        for result in self.results:
            if current_time - result.timestamp > max_age_seconds:
                old_results.append(result.segment_id)
                if result.segment_id in self.result_map:
                    del self.result_map[result.segment_id]
            else:
                new_results.append(result)
        
        self.results = new_results
        
        # Clean up overlap map
        for segment_id in old_segments:
            if segment_id in self.overlap_map:
                del self.overlap_map[segment_id]
        
        if old_segments or old_results:
            logger.info(f"Cleaned up {len(old_segments)} segments and {len(old_results)} results")