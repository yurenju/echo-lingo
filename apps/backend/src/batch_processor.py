#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Batch audio processor for MP3 file testing
Processes audio files in batch mode instead of real-time streaming
"""

import os
import time
import logging
import numpy as np
import torch
import gc
import librosa
from typing import Optional, List, Tuple, Dict, Any
from dataclasses import dataclass

try:
    from .vad_detector import VADDetector
    from .audio_buffer import AudioBuffer, AudioSegment
    from .audio_processor import AudioProcessor, ProcessingResult
    from .segment_tracker import SegmentTracker
    from .config import config
except ImportError:
    from vad_detector import VADDetector
    from audio_buffer import AudioBuffer, AudioSegment
    from audio_processor import AudioProcessor, ProcessingResult
    from segment_tracker import SegmentTracker
    from config import config

logger = logging.getLogger(__name__)

@dataclass
class BatchSegment:
    """Represents a batch-processed audio segment"""
    id: str
    start_time: float
    end_time: float
    duration: float
    audio_data: np.ndarray
    vad_info: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            'id': self.id,
            'start_time': self.start_time,
            'end_time': self.end_time,
            'duration': self.duration,
            'vad_info': self.vad_info
        }

class BatchAudioProcessor:
    """Batch processor for audio files with VAD-based segmentation"""
    
    def __init__(self, 
                 sample_rate: int = 16000,
                 vad_aggressiveness: int = 2,
                 min_segment_duration: float = 3.0,
                 max_segment_duration: float = 15.0,
                 min_pause_duration: float = 0.5):
        """Initialize batch audio processor
        
        Args:
            sample_rate: Target sample rate for processing
            vad_aggressiveness: VAD aggressiveness level (0-3)
            min_segment_duration: Minimum segment duration in seconds
            max_segment_duration: Maximum segment duration in seconds
            min_pause_duration: Minimum pause to trigger segmentation
        """
        self.sample_rate = sample_rate
        self.vad_aggressiveness = vad_aggressiveness
        self.min_segment_duration = min_segment_duration
        self.max_segment_duration = max_segment_duration
        self.min_pause_duration = min_pause_duration
        
        # Initialize VAD detector
        self.vad_detector = VADDetector(
            sample_rate=sample_rate,
            aggressiveness=vad_aggressiveness
        )
        logger.info(f"BatchAudioProcessor initialized: SR={sample_rate}, VAD={vad_aggressiveness}")
        
        # Processing statistics
        self.stats = {
            'total_duration': 0.0,
            'total_segments': 0,
            'processing_time': 0.0
        }
    
    def load_audio_file(self, file_path: str) -> Tuple[np.ndarray, float]:
        """Load audio file and convert to target format
        
        Args:
            file_path: Path to audio file (MP3 or other formats)
            
        Returns:
            Tuple of (audio_data, duration)
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Audio file not found: {file_path}")
        
        # Check file extension
        _, ext = os.path.splitext(file_path)
        if ext.lower() not in ['.mp3', '.wav', '.flac', '.m4a', '.ogg']:
            raise ValueError(f"Unsupported file format: {ext}")
        
        logger.info(f"Loading audio file: {file_path}")
        
        # Load audio with librosa (automatically handles MP3 and other formats)
        # sr=None preserves original sample rate, then we resample
        audio_data, original_sr = librosa.load(file_path, sr=None, mono=True)
        
        # Resample to target sample rate if needed
        if original_sr != self.sample_rate:
            logger.info(f"Resampling from {original_sr}Hz to {self.sample_rate}Hz")
            audio_data = librosa.resample(
                audio_data, 
                orig_sr=original_sr, 
                target_sr=self.sample_rate
            )
        
        # Ensure float32
        audio_data = audio_data.astype(np.float32)
        
        # Calculate duration
        duration = len(audio_data) / self.sample_rate
        
        logger.info(f"Loaded audio: duration={duration:.2f}s, samples={len(audio_data)}")
        self.stats['total_duration'] = duration
        
        return audio_data, duration
    
    def segment_audio(self, audio_data: np.ndarray) -> List[BatchSegment]:
        """Segment audio using VAD-based logic similar to real-time processing
        
        Args:
            audio_data: Complete audio data array
            
        Returns:
            List of BatchSegment objects
        """
        logger.info("Starting VAD-based segmentation")
        segments = []
        
        # Create audio buffer for segmentation (reuse existing logic)
        audio_buffer = AudioBuffer(
            sample_rate=self.sample_rate,
            max_duration=self.max_segment_duration,
            overlap_duration=2.0,  # 2 seconds overlap for context
            min_duration=self.min_segment_duration
        )
        
        # Process audio in chunks to simulate streaming behavior
        chunk_size = int(0.1 * self.sample_rate)  # 100ms chunks
        current_position = 0
        
        while current_position < len(audio_data):
            # Get next chunk
            end_position = min(current_position + chunk_size, len(audio_data))
            chunk = audio_data[current_position:end_position]
            
            # Append to buffer
            audio_buffer.append(chunk)
            
            # Check if we should process the buffer
            buffer_data = audio_buffer.get_buffer_with_context()
            buffer_duration = audio_buffer.get_duration()
            
            # Use same logic as real-time processing
            should_process, reason = self._should_process_buffer(
                buffer_data, 
                buffer_duration
            )
            
            if should_process:
                # Extract segment
                segment = audio_buffer.extract_segment(preserve_overlap=True)
                if segment:
                    # Calculate segment timing
                    segment_start = current_position / self.sample_rate - segment.duration
                    segment_end = segment_start + segment.duration
                    
                    # Get VAD info
                    contains_speech, speech_ratio = self.vad_detector.process_audio_segment(
                        segment.data,
                        frame_duration_ms=20
                    )
                    silence_duration = self.vad_detector.detect_silence_duration(
                        segment.data,
                        frame_duration_ms=20
                    )
                    
                    # Create batch segment
                    batch_segment = BatchSegment(
                        id=f"seg_{len(segments)+1:03d}",
                        start_time=max(0, segment_start),
                        end_time=segment_end,
                        duration=segment.duration,
                        audio_data=segment.data,
                        vad_info={
                            'speech_ratio': speech_ratio,
                            'silence_duration': silence_duration,
                            'contains_speech': contains_speech,
                            'trigger_reason': reason
                        }
                    )
                    segments.append(batch_segment)
                    
                    logger.info(f"Segment {batch_segment.id}: "
                              f"{batch_segment.start_time:.2f}-{batch_segment.end_time:.2f}s "
                              f"(duration={batch_segment.duration:.2f}s, reason={reason})")
            
            # Move to next chunk
            current_position = end_position
        
        # Process any remaining audio in buffer
        if audio_buffer.get_duration() > 0.5:  # At least 0.5 seconds
            segment = audio_buffer.extract_segment(preserve_overlap=False)
            if segment:
                segment_start = (len(audio_data) - len(segment.data)) / self.sample_rate
                segment_end = len(audio_data) / self.sample_rate
                
                # Get VAD info
                contains_speech, speech_ratio = self.vad_detector.process_audio_segment(
                    segment.data,
                    frame_duration_ms=20
                )
                silence_duration = self.vad_detector.detect_silence_duration(
                    segment.data,
                    frame_duration_ms=20
                )
                
                batch_segment = BatchSegment(
                    id=f"seg_{len(segments)+1:03d}",
                    start_time=segment_start,
                    end_time=segment_end,
                    duration=segment.duration,
                    audio_data=segment.data,
                    vad_info={
                        'speech_ratio': speech_ratio,
                        'silence_duration': silence_duration,
                        'contains_speech': contains_speech,
                        'trigger_reason': 'final_segment'
                    }
                )
                segments.append(batch_segment)
                
                logger.info(f"Final segment {batch_segment.id}: "
                          f"{batch_segment.start_time:.2f}-{batch_segment.end_time:.2f}s")
        
        self.stats['total_segments'] = len(segments)
        logger.info(f"Segmentation complete: {len(segments)} segments created")
        
        return segments
    
    def _should_process_buffer(self, audio_buffer: np.ndarray, buffer_duration: float) -> Tuple[bool, str]:
        """Determine if buffer should be processed (same logic as real-time)
        
        Args:
            audio_buffer: Audio buffer data
            buffer_duration: Duration of buffer in seconds
            
        Returns:
            Tuple of (should_process, reason)
        """
        # Check VAD results
        contains_speech, speech_ratio = self.vad_detector.process_audio_segment(
            audio_buffer,
            frame_duration_ms=20
        )
        silence_duration = self.vad_detector.detect_silence_duration(
            audio_buffer,
            frame_duration_ms=20
        )
        
        # Don't process if no speech detected
        if not contains_speech:
            return False, "no_speech"
        
        # Force processing if buffer is at maximum
        if buffer_duration >= self.max_segment_duration:
            return True, "max_duration"
        
        # Process if we have minimum duration and detected a natural pause
        if buffer_duration >= self.min_segment_duration:
            # Natural pause detected
            if silence_duration >= self.min_pause_duration:
                return True, "pause_detected"
            
            # Sentence likely complete
            if speech_ratio > 0.4 and silence_duration >= 0.3:
                return True, "sentence_complete"
        
        # Process if we have good amount of speech and a brief pause
        if buffer_duration >= 5.0:
            if speech_ratio > 0.3 and silence_duration >= 0.2:
                return True, "speech_segment_complete"
            
            # High confidence speech segment
            if speech_ratio > 0.6:
                return True, "high_speech_content"
        
        # Process longer segments with any pause
        if buffer_duration >= 10.0 and silence_duration >= 0.1:
            return True, "long_segment_with_pause"
        
        return False, "continue_buffering"
    
    def process_file(self, 
                     file_path: str,
                     audio_processor: Optional[AudioProcessor] = None,
                     progress_callback: Optional[callable] = None) -> Tuple[List[BatchSegment], List[ProcessingResult]]:
        """Process complete audio file
        
        Args:
            file_path: Path to audio file
            audio_processor: Optional AudioProcessor for transcription/translation
            progress_callback: Optional callback for progress updates
            
        Returns:
            Tuple of (segments, processing_results)
        """
        start_time = time.time()
        
        # Load audio file
        audio_data, duration = self.load_audio_file(file_path)
        
        # Segment audio
        segments = self.segment_audio(audio_data)
        
        # Process segments if audio processor provided
        results = []
        if audio_processor:
            logger.info(f"Processing {len(segments)} segments with transcription/translation")
            
            for i, segment in enumerate(segments):
                if progress_callback:
                    progress_callback(i + 1, len(segments))
                
                # Process segment
                result = audio_processor.process_segment(
                    audio_data=segment.audio_data,
                    preferred_language=None,  # Auto-detect
                    optimize_gpu=True
                )
                
                if result:
                    results.append(result)
                    logger.debug(f"Processed segment {segment.id}: {result.text[:50]}...")
                else:
                    results.append(None)
                    logger.warning(f"No result for segment {segment.id}")
                
                # Clean GPU memory periodically
                if i % 5 == 0 and torch.cuda.is_available():
                    torch.cuda.empty_cache()
                    gc.collect()
        
        # Calculate processing time
        self.stats['processing_time'] = time.time() - start_time
        
        logger.info(f"Processing complete: {len(segments)} segments in {self.stats['processing_time']:.2f}s")
        logger.info(f"Processing speed: {duration / self.stats['processing_time']:.1f}x real-time")
        
        return segments, results
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get processing statistics
        
        Returns:
            Dictionary of statistics
        """
        return self.stats.copy()