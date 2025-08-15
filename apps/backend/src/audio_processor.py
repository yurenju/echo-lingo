#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Audio processor module for dynamic segment processing
Handles variable-length audio segments with GPU memory optimization
"""

import numpy as np
import torch
import logging
import gc
from typing import Optional, Dict, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass 
class ProcessingResult:
    """Result from audio processing"""
    text: str
    language: str
    translation: str
    confidence: float
    segment_info: Dict[str, Any]

class AudioProcessor:
    """Processes variable-length audio segments with optimization"""
    
    def __init__(self, whisper_model, translation_model, tokenizer, device='cpu'):
        """Initialize audio processor
        
        Args:
            whisper_model: Loaded Whisper model
            translation_model: Loaded translation model
            tokenizer: Translation model tokenizer
            device: Processing device (cuda/cpu)
        """
        self.whisper_model = whisper_model
        self.translation_model = translation_model
        self.tokenizer = tokenizer
        self.device = device
        
        # Processing parameters
        self.max_segment_length = 15.0  # Maximum seconds for processing
        self.min_segment_length = 3.0   # Minimum seconds for quality
        
        logger.info(f"AudioProcessor initialized on {device}")
    
    def preprocess_audio(self, audio_data: np.ndarray, sample_rate: int = 16000) -> np.ndarray:
        """Preprocess audio for optimal processing
        
        Args:
            audio_data: Raw audio data
            sample_rate: Audio sample rate
            
        Returns:
            Preprocessed audio data
        """
        # Ensure float32
        if audio_data.dtype != np.float32:
            if audio_data.dtype == np.int16:
                audio_data = audio_data.astype(np.float32) / 32768.0
            else:
                audio_data = audio_data.astype(np.float32)
        
        # Normalize audio levels
        max_val = np.abs(audio_data).max()
        if max_val > 0:
            # Normalize to prevent clipping but maintain dynamics
            if max_val > 0.95:
                audio_data = audio_data * (0.95 / max_val)
        
        # Trim silence from ends (optional, mild trimming)
        # This helps Whisper focus on actual speech
        threshold = 0.001
        
        # Find first non-silent sample
        start_idx = 0
        for i in range(len(audio_data)):
            if abs(audio_data[i]) > threshold:
                start_idx = max(0, i - sample_rate // 100)  # Keep 10ms before speech
                break
        
        # Find last non-silent sample
        end_idx = len(audio_data)
        for i in range(len(audio_data) - 1, -1, -1):
            if abs(audio_data[i]) > threshold:
                end_idx = min(len(audio_data), i + sample_rate // 100)  # Keep 10ms after speech
                break
        
        # Trim if significant silence detected
        if end_idx - start_idx < len(audio_data) * 0.9:  # Only trim if >10% is silence
            audio_data = audio_data[start_idx:end_idx]
            logger.debug(f"Trimmed audio: removed {start_idx} samples from start, {len(audio_data)-end_idx} from end")
        
        return audio_data
    
    def process_segment(self, 
                       audio_data: np.ndarray,
                       preferred_language: Optional[str] = None,
                       optimize_gpu: bool = True) -> Optional[ProcessingResult]:
        """Process audio segment with dynamic length handling
        
        Args:
            audio_data: Audio data to process
            preferred_language: Preferred language for transcription
            optimize_gpu: Whether to optimize GPU memory usage
            
        Returns:
            ProcessingResult or None if processing fails
        """
        try:
            # Preprocess audio
            audio_data = self.preprocess_audio(audio_data)
            
            # Check segment length
            duration = len(audio_data) / 16000  # Assuming 16kHz
            if duration < 0.5:  # Too short
                logger.warning(f"Audio segment too short: {duration:.2f}s")
                return None
            
            # Transcribe with Whisper
            logger.debug(f"Transcribing {duration:.2f}s audio segment")
            
            # Use no_grad and optimize memory for long segments
            with torch.no_grad():
                # For very long segments, consider chunking
                if duration > 30 and optimize_gpu:
                    # Process in chunks for very long audio
                    result = self._transcribe_chunked(audio_data, preferred_language)
                else:
                    # Normal processing
                    result = self.whisper_model.transcribe(
                        audio_data,
                        language=preferred_language,
                        fp16=(self.device != "cpu"),
                        task='transcribe',
                        best_of=1,  # Reduce beam search for speed
                        temperature=0  # Deterministic output
                    )
            
            text = result.get('text', '').strip()
            language = result.get('language', 'unknown')
            
            # Get confidence from segments if available
            segments = result.get('segments', [])
            avg_confidence = 0.0
            if segments:
                confidences = [seg.get('no_speech_prob', 0) for seg in segments]
                avg_confidence = 1.0 - (sum(confidences) / len(confidences)) if confidences else 0.0
            
            if not text:
                logger.debug("No text transcribed from audio")
                return None
            
            # Translate if applicable
            translation = ""
            if language in ['en', 'ja']:
                translation = self._translate_with_optimization(text, language, optimize_gpu)
            
            # Clean up GPU memory if needed
            if optimize_gpu and self.device != "cpu":
                torch.cuda.empty_cache()
                gc.collect()
            
            return ProcessingResult(
                text=text,
                language=language,
                translation=translation,
                confidence=avg_confidence,
                segment_info={
                    'duration': duration,
                    'samples': len(audio_data),
                    'segments': len(segments)
                }
            )
            
        except Exception as e:
            logger.error(f"Error processing segment: {e}")
            return None
    
    def _transcribe_chunked(self, audio_data: np.ndarray, preferred_language: Optional[str]) -> dict:
        """Transcribe very long audio in chunks to manage memory
        
        Args:
            audio_data: Long audio data
            preferred_language: Preferred language
            
        Returns:
            Transcription result
        """
        chunk_size = 30 * 16000  # 30 seconds per chunk
        overlap = 2 * 16000  # 2 seconds overlap
        
        chunks = []
        for i in range(0, len(audio_data), chunk_size - overlap):
            chunk = audio_data[i:i + chunk_size]
            if len(chunk) > 16000:  # At least 1 second
                chunks.append(chunk)
        
        all_text = []
        detected_language = None
        
        for i, chunk in enumerate(chunks):
            logger.debug(f"Processing chunk {i+1}/{len(chunks)}")
            result = self.whisper_model.transcribe(
                chunk,
                language=preferred_language or detected_language,
                fp16=(self.device != "cpu"),
                task='transcribe'
            )
            
            if not detected_language:
                detected_language = result.get('language')
            
            chunk_text = result.get('text', '').strip()
            if chunk_text:
                all_text.append(chunk_text)
            
            # Clear GPU cache between chunks
            if self.device != "cpu":
                torch.cuda.empty_cache()
        
        return {
            'text': ' '.join(all_text),
            'language': detected_language or 'unknown',
            'segments': []
        }
    
    def _translate_with_optimization(self, text: str, source_lang: str, optimize_gpu: bool) -> str:
        """Translate text with GPU optimization
        
        Args:
            text: Text to translate
            source_lang: Source language code
            optimize_gpu: Whether to optimize GPU usage
            
        Returns:
            Translated text
        """
        try:
            # Map language codes for NLLB
            lang_map = {
                'en': 'eng_Latn',
                'ja': 'jpn_Jpan'
            }
            source_nllb = lang_map.get(source_lang, 'eng_Latn')
            
            # Set source language
            self.tokenizer.src_lang = source_nllb
            
            # For very long text, split into sentences
            if len(text) > 500 and optimize_gpu:
                # Simple sentence splitting (can be improved)
                sentences = text.replace('。', '.|').replace('．', '.|').replace('. ', '.|').split('|')
                sentences = [s.strip() for s in sentences if s.strip()]
                
                translations = []
                for sentence in sentences:
                    if sentence:
                        trans = self._translate_single(sentence)
                        if trans:
                            translations.append(trans)
                
                return ''.join(translations)
            else:
                return self._translate_single(text)
                
        except Exception as e:
            logger.error(f"Translation error: {e}")
            return f"Translation error: {str(e)}"
    
    def _translate_single(self, text: str) -> str:
        """Translate a single piece of text
        
        Args:
            text: Text to translate
            
        Returns:
            Translated text
        """
        # Encode text
        encoded = self.tokenizer(text, return_tensors="pt", padding=True, truncation=True, max_length=512)
        encoded = {k: v.to(self.device) for k, v in encoded.items()}
        
        # Generate translation
        with torch.no_grad():
            generated_tokens = self.translation_model.generate(
                **encoded,
                forced_bos_token_id=self.tokenizer.convert_tokens_to_ids("zho_Hant"),
                max_length=512,
                num_beams=1,  # Reduce beam search for speed
                early_stopping=True
            )
        
        # Decode translation
        translated = self.tokenizer.batch_decode(generated_tokens, skip_special_tokens=True)[0]
        return translated