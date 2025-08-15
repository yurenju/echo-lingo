#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Translator service - adapted from POC
Handles audio capture and real-time translation
"""

import sys
import time
import queue
import threading
import numpy as np
import torch
import whisper
import pyaudiowpatch as pyaudio
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
import os
import warnings
import logging
try:
    # Try relative imports first (when used as a module)
    from .vad_detector import VADDetector
    from .audio_buffer import AudioBuffer, AudioSegment
    from .config import config
    from .audio_processor import AudioProcessor, ProcessingResult
    from .segment_tracker import SegmentTracker, SegmentMetadata, TranscriptionResult
except ImportError:
    # Fall back to absolute imports (when run directly)
    from vad_detector import VADDetector
    from audio_buffer import AudioBuffer, AudioSegment
    from config import config
    from audio_processor import AudioProcessor, ProcessingResult
    from segment_tracker import SegmentTracker, SegmentMetadata, TranscriptionResult

# Suppress warnings
warnings.filterwarnings("ignore")

# Force NVIDIA GPU
os.environ['CUDA_DEVICE_ORDER'] = 'PCI_BUS_ID'
os.environ['CUDA_VISIBLE_DEVICES'] = '0'

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TranslatorService:
    def __init__(self, preferred_language='ja', vad_aggressiveness=2):
        """Initialize the translator service
        
        Args:
            preferred_language: 'ja', 'en', or None for auto-detect (default: 'ja' for Japanese content)
            vad_aggressiveness: VAD aggressiveness level (0-3), default 2 for balanced
        """
        self.device = self.select_nvidia_gpu()
        logger.info(f"Using device: {self.device}")
        self.preferred_language = preferred_language  # Can be 'ja', 'en', or None
        logger.info(f"Preferred language: {self.preferred_language if self.preferred_language else 'auto-detect'}")
        
        # Audio parameters (from POC)
        self.CHUNK = 1024
        self.FORMAT = pyaudio.paInt16
        self.CHANNELS = 2
        self.RATE = 16000
        self.RECORD_SECONDS = 2  # Process every 2 seconds (will be replaced with VAD-based processing)
        
        # Initialize VAD detector
        self.vad_detector = VADDetector(sample_rate=self.RATE, aggressiveness=vad_aggressiveness)
        logger.info(f"VAD detector initialized with aggressiveness={vad_aggressiveness}")
        
        # Initialize audio buffer for sliding window
        self.audio_buffer = AudioBuffer(
            sample_rate=self.RATE,
            max_duration=config.vad.max_segment_duration,  # 15 seconds max
            overlap_duration=2.0,  # 2 seconds overlap for context
            min_duration=config.vad.min_segment_duration  # 3 seconds minimum
        )
        logger.info("Audio buffer initialized for sliding window processing")
        
        # Queues for audio processing
        self.audio_queue = queue.Queue()
        self.result_queue = None  # Will be set by Flask app
        self.running = False
        
        # Initialize PyAudio
        self.audio = pyaudio.PyAudio()
        
        # Load models
        logger.info("Loading Whisper model (small)...")
        # Upgraded from 'base' to 'small' for better accuracy (especially for Japanese)
        # small model: 244M parameters, ~2GB VRAM, much better accuracy than base (39M parameters)
        self.whisper_model = whisper.load_model("small", device=self.device)
        
        logger.info("Loading NLLB translation model (Traditional Chinese support)...")
        # Using NLLB-200 distilled version (smaller but still accurate)
        model_name = "facebook/nllb-200-distilled-600M"
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.translation_model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(self.device)
        
        # NLLB language codes
        # Source languages: eng_Latn (English), jpn_Jpan (Japanese)
        # Target language: zho_Hant (Traditional Chinese)
        self.target_lang = "zho_Hant"
        
        # Initialize audio processor for optimized processing
        self.audio_processor = AudioProcessor(
            whisper_model=self.whisper_model,
            translation_model=self.translation_model,
            tokenizer=self.tokenizer,
            device=self.device
        )
        
        # Initialize segment tracker for result management
        self.segment_tracker = SegmentTracker(
            max_history=50,
            similarity_threshold=0.8
        )
        
        logger.info("Models loaded successfully!")
        
    def select_nvidia_gpu(self):
        """Select NVIDIA GPU (prioritize over Intel GPU)"""
        if torch.cuda.is_available():
            gpu_count = torch.cuda.device_count()
            logger.info(f"Found {gpu_count} GPU(s)")
            for i in range(gpu_count):
                device_name = torch.cuda.get_device_name(i)
                logger.info(f"  GPU {i}: {device_name}")
                if "NVIDIA" in device_name.upper():
                    torch.cuda.set_device(i)
                    return f"cuda:{i}"
            return "cuda:0"
        return "cpu"
    
    def get_audio_devices(self):
        """Get available audio devices"""
        info = self.audio.get_host_api_info_by_index(0)
        numdevices = info.get('deviceCount')
        
        mic_device = None
        loopback_device = None
        
        for i in range(0, numdevices):
            device_info = self.audio.get_device_info_by_host_api_device_index(0, i)
            if device_info.get('maxInputChannels') > 0:
                device_name = device_info.get('name')
                logger.debug(f"Input Device {i}: {device_name}")
                
                # Find microphone
                if mic_device is None and "microphone" in device_name.lower():
                    mic_device = i
                    
                # Find WASAPI loopback device for system audio
                if "wasapi" in device_name.lower() and "loopback" in device_name.lower():
                    loopback_device = i
                    
        return mic_device, loopback_device
    
    def capture_audio(self):
        """Capture audio from both microphone and system audio"""
        mic_device, loopback_device = self.get_audio_devices()
        
        # Open microphone stream
        mic_stream = None
        if mic_device is not None:
            try:
                mic_stream = self.audio.open(
                    format=self.FORMAT,
                    channels=1,
                    rate=self.RATE,
                    input=True,
                    input_device_index=mic_device,
                    frames_per_buffer=self.CHUNK
                )
                logger.info("Microphone connected")
            except Exception as e:
                logger.error(f"Failed to connect microphone: {e}")
        
        # Open system audio stream (WASAPI loopback)
        system_stream = None
        if loopback_device is not None:
            try:
                # Get the device info for loopback
                loopback_info = self.audio.get_device_info_by_index(loopback_device)
                system_stream = self.audio.open(
                    format=self.FORMAT,
                    channels=loopback_info['maxInputChannels'],
                    rate=int(loopback_info['defaultSampleRate']),
                    input=True,
                    input_device_index=loopback_device,
                    frames_per_buffer=self.CHUNK
                )
                logger.info("System audio connected")
            except Exception as e:
                logger.error(f"Failed to connect system audio: {e}")
        
        logger.info("Starting audio capture with sliding window...")
        
        # Track time for periodic checks
        last_check_time = time.time()
        check_interval = 0.1  # Check every 100ms
        
        while self.running:
            # Read audio chunk
            combined_audio = np.zeros(self.CHUNK, dtype=np.int16)
            
            # Read from microphone
            if mic_stream and mic_stream.is_active():
                try:
                    mic_data = mic_stream.read(self.CHUNK, exception_on_overflow=False)
                    mic_array = np.frombuffer(mic_data, dtype=np.int16)
                    combined_audio += mic_array[:self.CHUNK]
                except:
                    pass
            
            # Read from system audio
            if system_stream and system_stream.is_active():
                try:
                    system_data = system_stream.read(self.CHUNK, exception_on_overflow=False)
                    system_array = np.frombuffer(system_data, dtype=np.int16)
                    # Handle multi-channel audio by averaging
                    if len(system_array) > self.CHUNK:
                        system_array = system_array.reshape(-1, 2).mean(axis=1).astype(np.int16)
                    combined_audio += system_array[:self.CHUNK]
                except:
                    pass
            
            # Convert to float32 and append to buffer
            audio_float = combined_audio.astype(np.float32) / 32768.0
            self.audio_buffer.append(audio_float)
            
            # Check if we should process the buffer
            current_time = time.time()
            if current_time - last_check_time >= check_interval:
                last_check_time = current_time
                
                # Get current buffer
                buffer_data = self.audio_buffer.get_buffer_with_context()
                buffer_duration = self.audio_buffer.get_duration()
                
                # Check for long silence (clear buffer if detected)
                if buffer_duration > config.vad.long_silence_duration:
                    if self.audio_buffer.detect_long_silence(self.vad_detector, config.vad.long_silence_duration):
                        logger.info("Long silence detected, clearing buffer")
                        self.audio_buffer.clear(preserve_overlap=False)
                        continue
                
                # Check if we should process the buffer
                should_process, reason = self.should_process_audio(buffer_data, buffer_duration)
                
                if should_process:
                    logger.info(f"Processing audio segment: duration={buffer_duration:.2f}s, reason={reason}")
                    
                    # Extract segment for processing
                    segment = self.audio_buffer.extract_segment(preserve_overlap=True)
                    if segment:
                        # Track segment with overlap info
                        overlap_start = None
                        overlap_end = None
                        if self.audio_buffer.get_overlap_ratio() > 0:
                            overlap_samples = len(self.audio_buffer.overlap_buffer)
                            overlap_start = 0
                            overlap_end = overlap_samples
                        
                        # Track in segment tracker
                        segment_metadata = self.segment_tracker.track_segment(
                            audio_data=segment.data,
                            timestamp=segment.timestamp,
                            duration=segment.duration,
                            overlap_start=overlap_start,
                            overlap_end=overlap_end
                        )
                        
                        # Add segment ID to the segment object
                        segment.segment_id = segment_metadata.segment_id
                        
                        # Add segment to processing queue
                        self.audio_queue.put(segment)
                        
                        # Log buffer statistics
                        stats = self.audio_buffer.get_statistics()
                        logger.debug(f"Buffer stats after extraction: {stats}")
        
        # Clean up
        if mic_stream:
            mic_stream.stop_stream()
            mic_stream.close()
        if system_stream:
            system_stream.stop_stream()
            system_stream.close()
    
    def process_audio(self):
        """Process audio from queue with dynamic segment handling"""
        last_cleanup_time = time.time()
        cleanup_interval = 60.0  # Clean up every minute
        
        while self.running:
            try:
                # Periodic cleanup of old segments
                current_time = time.time()
                if current_time - last_cleanup_time > cleanup_interval:
                    self.segment_tracker.cleanup_old_segments(max_age_seconds=300)
                    last_cleanup_time = current_time
                # Get audio segment from queue
                segment = self.audio_queue.get(timeout=1)
                
                # Handle both AudioSegment and raw array for backward compatibility
                if isinstance(segment, AudioSegment):
                    audio_data = segment.data
                    segment_timestamp = segment.timestamp
                    segment_duration = segment.duration
                    segment_id = segment.segment_id or self.segment_tracker.generate_segment_id(segment_timestamp, audio_data)
                    logger.info(f"Processing segment {segment_id}: duration={segment_duration:.2f}s, samples={len(audio_data)}")
                else:
                    # Legacy support for raw audio array
                    audio_data = segment
                    segment_timestamp = time.time()
                    segment_duration = len(audio_data) / self.RATE
                    segment_id = self.segment_tracker.generate_segment_id(segment_timestamp, audio_data)
                
                # Use AudioProcessor for optimized processing
                result = self.audio_processor.process_segment(
                    audio_data=audio_data,
                    preferred_language=self.preferred_language,
                    optimize_gpu=(self.device != "cpu")
                )
                
                if result:
                    # Filter out very low confidence results (threshold: 0.3)
                    if result.confidence < 0.3:
                        logger.info(f"[FILTERED] Very low confidence result (confidence={result.confidence:.2f}): {result.text[:50]}...")
                        continue
                    
                    # Mark partial results for low confidence (0.3-0.5)
                    is_partial = result.confidence < 0.5
                    
                    logger.info(f"[Original-{result.language}] {result.text}")
                    if result.translation:
                        logger.info(f"[Traditional Chinese] {result.translation}")
                    
                    # Track result and check for updates/duplicates
                    tracked_result = self.segment_tracker.track_result(
                        segment_id=segment_id,
                        text=result.text,
                        translation=result.translation,
                        language=result.language,
                        confidence=result.confidence
                    )
                    
                    # Determine if we should send this result
                    should_send = self.segment_tracker.should_send_result(tracked_result)
                    
                    if should_send:
                        # Add "..." suffix for partial results
                        display_text = result.text
                        display_translation = result.translation
                        
                        if is_partial:
                            if display_text and not display_text.endswith("..."):
                                display_text = display_text + "..."
                            if display_translation and not display_translation.endswith("..."):
                                display_translation = display_translation + "..."
                            logger.info(f"[PARTIAL] Low confidence (confidence={result.confidence:.2f}), marked as processing")
                        
                        # Create result object with tracking info
                        result_obj = {
                            "type": "partial" if is_partial else ("transcription" if not tracked_result.is_update else "update"),
                            "segment_id": segment_id,
                            "language": result.language,
                            "text": display_text,
                            "translation": display_translation,
                            "timestamp": segment_timestamp,
                            "duration": segment_duration,
                            "confidence": result.confidence,
                            "segment_info": result.segment_info,
                            "replaces": tracked_result.replaces,  # ID of segment this replaces
                            "partial": is_partial
                        }
                        
                        # Send to result queue if available
                        if self.result_queue:
                            try:
                                self.result_queue.put_nowait(result_obj)
                                # Use INFO level to track updates
                                if tracked_result.is_update and tracked_result.replaces:
                                    logger.info(f"[UPDATE] Segment {segment_id} replaces {tracked_result.replaces} (similarity={tracked_result.similarity_score:.2f})")
                                else:
                                    logger.debug(f"Sent result for segment {segment_id}")
                            except queue.Full:
                                logger.warning("Result queue is full")
                    else:
                        logger.info(f"[SKIP] Duplicate result for segment {segment_id} (similarity={tracked_result.similarity_score:.2f})")
                    
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Processing error: {e}")
    
    def translate(self, text, source_lang):
        """Translate to Traditional Chinese using NLLB"""
        try:
            # Set source language code
            if source_lang == 'en':
                src_lang = "eng_Latn"
            elif source_lang == 'ja':
                src_lang = "jpn_Jpan"
            else:
                return "Unsupported language"
            
            # Set tokenizer source language
            self.tokenizer.src_lang = src_lang
            
            # Encode input text
            encoded = self.tokenizer(text, return_tensors="pt", padding=True, truncation=True, max_length=512)
            encoded = {k: v.to(self.device) for k, v in encoded.items()}
            
            # Generate translation
            with torch.no_grad():
                generated_tokens = self.translation_model.generate(
                    **encoded,
                    forced_bos_token_id=self.tokenizer.convert_tokens_to_ids(self.target_lang),
                    max_length=512
                )
            
            # Decode translation result
            translated = self.tokenizer.batch_decode(generated_tokens, skip_special_tokens=True)[0]
            return translated
            
        except Exception as e:
            return f"Translation error: {str(e)}"
    
    def detect_speech_in_audio(self, audio_data: np.ndarray) -> tuple:
        """Detect speech in audio data using VAD
        
        Args:
            audio_data: Audio data as numpy array (float32)
        
        Returns:
            Tuple of (contains_speech, speech_ratio, silence_duration)
        """
        # Use VAD to check for speech
        contains_speech, speech_ratio = self.vad_detector.process_audio_segment(
            audio_data, 
            frame_duration_ms=20
        )
        
        # Detect trailing silence duration
        silence_duration = self.vad_detector.detect_silence_duration(
            audio_data,
            frame_duration_ms=20
        )
        
        return contains_speech, speech_ratio, silence_duration
    
    def should_process_audio(self, audio_buffer: np.ndarray, buffer_duration: float) -> tuple:
        """Determine if audio buffer should be processed based on VAD
        
        Args:
            audio_buffer: Accumulated audio buffer
            buffer_duration: Duration of buffer in seconds
        
        Returns:
            Tuple of (should_process, reason)
                should_process: Boolean indicating if buffer should be processed
                reason: String describing why processing was triggered
        """
        # Check VAD results
        contains_speech, speech_ratio, silence_duration = self.detect_speech_in_audio(audio_buffer)
        
        # Don't process if no speech detected at all
        if not contains_speech:
            return False, "no_speech"
        
        # Force processing if buffer is at maximum (15 seconds)
        if buffer_duration >= config.vad.max_segment_duration:
            return True, "max_duration"
        
        # Process if we have minimum duration and detected a natural pause
        if buffer_duration >= config.vad.min_segment_duration:
            # Natural pause detected (configurable threshold)
            if silence_duration >= config.vad.min_pause_duration:
                return True, "pause_detected"
            
            # Sentence likely complete (high speech ratio followed by silence)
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
    
    def set_vad_aggressiveness(self, aggressiveness: int):
        """Update VAD aggressiveness setting
        
        Args:
            aggressiveness: VAD aggressiveness level (0-3)
        """
        if self.vad_detector:
            self.vad_detector.set_aggressiveness(aggressiveness)
            logger.info(f"VAD aggressiveness updated to {aggressiveness}")
    
    def start(self):
        """Start the translator service"""
        if self.running:
            logger.warning("Service is already running")
            return
            
        self.running = True
        
        # Start audio capture thread
        capture_thread = threading.Thread(target=self.capture_audio, daemon=True)
        capture_thread.start()
        
        # Start processing thread
        process_thread = threading.Thread(target=self.process_audio, daemon=True)
        process_thread.start()
        
        logger.info("Translator service started")
    
    def stop(self):
        """Stop the translator service"""
        if not self.running:
            logger.warning("Service is not running")
            return
            
        self.running = False
        time.sleep(1)  # Give threads time to stop
        logger.info("Translator service stopped")
    
    def cleanup(self):
        """Clean up resources"""
        self.stop()
        self.audio.terminate()
        logger.info("Resources cleaned up")