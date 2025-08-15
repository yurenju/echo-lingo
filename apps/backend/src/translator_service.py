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
from .vad_detector import VADDetector

# Suppress warnings
warnings.filterwarnings("ignore")

# Force NVIDIA GPU
os.environ['CUDA_DEVICE_ORDER'] = 'PCI_BUS_ID'
os.environ['CUDA_VISIBLE_DEVICES'] = '0'

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TranslatorService:
    def __init__(self, preferred_language=None, vad_aggressiveness=2):
        """Initialize the translator service
        
        Args:
            preferred_language: 'ja', 'en', or None for auto-detect
            vad_aggressiveness: VAD aggressiveness level (0-3), default 2 for balanced
        """
        self.device = self.select_nvidia_gpu()
        logger.info(f"Using device: {self.device}")
        self.preferred_language = preferred_language  # Can be 'ja', 'en', or None
        
        # Audio parameters (from POC)
        self.CHUNK = 1024
        self.FORMAT = pyaudio.paInt16
        self.CHANNELS = 2
        self.RATE = 16000
        self.RECORD_SECONDS = 2  # Process every 2 seconds (will be replaced with VAD-based processing)
        
        # Initialize VAD detector
        self.vad_detector = VADDetector(sample_rate=self.RATE, aggressiveness=vad_aggressiveness)
        logger.info(f"VAD detector initialized with aggressiveness={vad_aggressiveness}")
        
        # Queues for audio processing
        self.audio_queue = queue.Queue()
        self.result_queue = None  # Will be set by Flask app
        self.running = False
        
        # Initialize PyAudio
        self.audio = pyaudio.PyAudio()
        
        # Load models
        logger.info("Loading Whisper model...")
        self.whisper_model = whisper.load_model("base", device=self.device)
        
        logger.info("Loading NLLB translation model (Traditional Chinese support)...")
        # Using NLLB-200 distilled version (smaller but still accurate)
        model_name = "facebook/nllb-200-distilled-600M"
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.translation_model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(self.device)
        
        # NLLB language codes
        # Source languages: eng_Latn (English), jpn_Jpan (Japanese)
        # Target language: zho_Hant (Traditional Chinese)
        self.target_lang = "zho_Hant"
        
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
        
        logger.info("Starting audio capture...")
        
        while self.running:
            audio_data = []
            
            # Collect audio for RECORD_SECONDS
            for _ in range(0, int(self.RATE / self.CHUNK * self.RECORD_SECONDS)):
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
                
                audio_data.append(combined_audio)
            
            # Convert to float32 for Whisper
            audio_array = np.concatenate(audio_data).astype(np.float32) / 32768.0
            
            # Add to queue for processing (only if there's sound)
            if np.abs(audio_array).mean() > 0.001:
                self.audio_queue.put(audio_array)
        
        # Clean up
        if mic_stream:
            mic_stream.stop_stream()
            mic_stream.close()
        if system_stream:
            system_stream.stop_stream()
            system_stream.close()
    
    def process_audio(self):
        """Process audio from queue"""
        while self.running:
            try:
                # Get audio from queue
                audio_data = self.audio_queue.get(timeout=1)
                
                # Transcribe with Whisper
                with torch.no_grad():
                    # Use preferred language if set, otherwise auto-detect
                    result = self.whisper_model.transcribe(
                        audio_data,
                        language=self.preferred_language,  # 'ja', 'en', or None
                        fp16=(self.device != "cpu"),
                        task='transcribe'  # Don't translate, just transcribe
                    )
                
                text = result.get('text', '').strip()
                language = result.get('language', 'unknown')
                
                if text:
                    logger.info(f"[Original-{language}] {text}")
                    
                    # Translate based on detected language
                    if language in ['en', 'ja']:
                        translated_text = self.translate(text, language)
                        logger.info(f"[Traditional Chinese] {translated_text}")
                        
                        # Create result object
                        result_obj = {
                            "type": "transcription",
                            "language": language,
                            "text": text,
                            "translation": translated_text,
                            "timestamp": time.time()
                        }
                        
                        # Send to result queue if available
                        if self.result_queue:
                            try:
                                self.result_queue.put_nowait(result_obj)
                            except queue.Full:
                                logger.warning("Result queue is full")
                    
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
        
        # Force processing if buffer is getting too long (approaching 15 seconds)
        if buffer_duration >= 15.0:
            return True, "max_duration"
        
        # Process if we have at least 3 seconds and detected a pause
        if buffer_duration >= 3.0 and silence_duration >= 0.5:
            return True, "pause_detected"
        
        # Process if we have significant speech content and some silence
        if buffer_duration >= 5.0 and speech_ratio > 0.3 and silence_duration >= 0.3:
            return True, "speech_segment_complete"
        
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