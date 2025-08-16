#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
MP3 File Test Tool for Echo Lingo
Test transcription and translation with MP3 files using the same VAD logic as real-time system
"""

import sys
import os
import time
import argparse
import logging
import warnings
import torch
import whisper
import yaml
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

# Suppress warnings
warnings.filterwarnings("ignore")

# Fix Windows console encoding
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from batch_processor import BatchAudioProcessor, BatchSegment
    from audio_processor import AudioProcessor
    from config import TestToolConfig, YAMLOutputConfig
except ImportError as e:
    print(f"Error importing modules: {e}")
    print("Make sure all required modules are in the same directory")
    sys.exit(1)

# Setup logging
def setup_logging(log_level: str = "INFO", log_file: Optional[str] = None):
    """Setup logging configuration
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR)
        log_file: Optional log file path
    """
    handlers = [logging.StreamHandler()]
    
    if log_file:
        handlers.append(logging.FileHandler(log_file, encoding='utf-8'))
    
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=handlers
    )

class MP3TestTool:
    """Main test tool for processing MP3 files"""
    
    def __init__(self, config: TestToolConfig):
        """Initialize test tool
        
        Args:
            config: Test tool configuration
        """
        self.config = config
        self.device = self._select_device()
        self.logger = logging.getLogger(__name__)
        
        self.logger.info(f"Initializing MP3 test tool on {self.device}")
        
        # Load models
        self._load_models()
        
        # Initialize processors
        self.batch_processor = BatchAudioProcessor(
            sample_rate=config.audio.sample_rate,
            vad_aggressiveness=config.vad.aggressiveness,
            min_segment_duration=config.vad.min_segment_duration,
            max_segment_duration=config.vad.max_segment_duration,
            min_pause_duration=config.vad.min_pause_duration
        )
        
        self.audio_processor = AudioProcessor(
            whisper_model=self.whisper_model,
            translation_model=self.translation_model,
            tokenizer=self.tokenizer,
            device=self.device
        )
        
        self.logger.info("Test tool initialized successfully")
    
    def _select_device(self) -> str:
        """Select processing device (CUDA or CPU)
        
        Returns:
            Device string (cuda:0 or cpu)
        """
        if not self.config.use_gpu:
            return "cpu"
        
        if torch.cuda.is_available():
            gpu_count = torch.cuda.device_count()
            self.logger.info(f"Found {gpu_count} GPU(s)")
            
            for i in range(gpu_count):
                device_name = torch.cuda.get_device_name(i)
                self.logger.info(f"  GPU {i}: {device_name}")
                
                # Prefer NVIDIA over Intel
                if "NVIDIA" in device_name.upper():
                    torch.cuda.set_device(i)
                    return f"cuda:{i}"
            
            return "cuda:0"
        
        self.logger.warning("No GPU available, using CPU")
        return "cpu"
    
    def _load_models(self):
        """Load Whisper and translation models"""
        self.logger.info(f"Loading Whisper model ({self.config.whisper_model_size})...")
        self.whisper_model = whisper.load_model(
            self.config.whisper_model_size, 
            device=self.device
        )
        
        self.logger.info("Loading NLLB translation model...")
        model_name = "facebook/nllb-200-distilled-600M"
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.translation_model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
        self.translation_model.to(self.device)
        
        self.logger.info("Models loaded successfully")
    
    def process_file(self, 
                    input_file: str, 
                    output_file: Optional[str] = None) -> Dict[str, Any]:
        """Process an MP3 file
        
        Args:
            input_file: Path to input MP3 file
            output_file: Optional output YAML file path
            
        Returns:
            Dictionary containing processing results
        """
        # Validate input file
        if not os.path.exists(input_file):
            raise FileNotFoundError(f"Input file not found: {input_file}")
        
        # Check file extension
        _, ext = os.path.splitext(input_file)
        if ext.lower() not in ['.mp3', '.wav', '.flac', '.m4a']:
            raise ValueError(f"Unsupported file format: {ext}")
        
        # Determine output file
        if output_file is None:
            base_name = os.path.splitext(input_file)[0]
            output_file = f"{base_name}.yaml"
        
        self.logger.info(f"Processing: {input_file}")
        self.logger.info(f"Output will be saved to: {output_file}")
        
        # Start processing
        start_time = time.time()
        
        # Progress callback
        def progress_callback(current: int, total: int):
            if self.config.show_progress:
                percentage = (current / total) * 100
                print(f"\rProcessing segments: {current}/{total} ({percentage:.1f}%)", 
                      end='', flush=True)
        
        # Process file with batch processor
        segments, results = self.batch_processor.process_file(
            file_path=input_file,
            audio_processor=self.audio_processor,
            progress_callback=progress_callback if self.config.show_progress else None
        )
        
        if self.config.show_progress:
            print()  # New line after progress
        
        # Calculate statistics
        total_time = time.time() - start_time
        stats = self._calculate_statistics(segments, results, total_time)
        
        # Prepare output data
        output_data = self._prepare_output(
            input_file=input_file,
            segments=segments,
            results=results,
            statistics=stats
        )
        
        # Save to YAML file
        self._save_yaml(output_file, output_data)
        
        # Print summary
        self._print_summary(stats)
        
        return output_data
    
    def _calculate_statistics(self, 
                             segments: List[BatchSegment],
                             results: List[Any],
                             processing_time: float) -> Dict[str, Any]:
        """Calculate processing statistics
        
        Args:
            segments: List of audio segments
            results: List of processing results
            processing_time: Total processing time
            
        Returns:
            Dictionary of statistics
        """
        valid_results = [r for r in results if r is not None]
        
        total_duration = sum(seg.duration for seg in segments)
        avg_confidence = 0.0
        
        if valid_results:
            confidences = [r.confidence for r in valid_results if hasattr(r, 'confidence')]
            if confidences:
                avg_confidence = sum(confidences) / len(confidences)
        
        return {
            'total_segments': len(segments),
            'successful_segments': len(valid_results),
            'total_duration': round(total_duration, 2),
            'processing_time': round(processing_time, 2),
            'processing_speed': round(total_duration / processing_time, 1) if processing_time > 0 else 0,
            'average_confidence': round(avg_confidence, 3),
            'device_used': self.device
        }
    
    def _prepare_output(self,
                       input_file: str,
                       segments: List[BatchSegment],
                       results: List[Any],
                       statistics: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare output data structure
        
        Args:
            input_file: Input file path
            segments: List of segments
            results: List of processing results
            statistics: Processing statistics
            
        Returns:
            Dictionary ready for YAML output
        """
        yaml_config = YAMLOutputConfig()
        
        output = {}
        
        # Metadata section
        if yaml_config.include_metadata:
            output['metadata'] = {
                'timestamp': datetime.now().isoformat(),
                'input_file': input_file,
                'duration': statistics['total_duration'],
                'sample_rate': self.config.audio.sample_rate,
                'vad_parameters': self.config.vad.to_dict(),
                'model_info': {
                    'whisper_model': self.config.whisper_model_size,
                    'translation_model': 'facebook/nllb-200-distilled-600M',
                    'device': self.device
                }
            }
        
        # Segments section
        if yaml_config.include_segments:
            output['segments'] = []
            
            for i, (seg, result) in enumerate(zip(segments, results)):
                segment_data = {
                    'id': seg.id,
                    'start_time': round(seg.start_time, 2),
                    'end_time': round(seg.end_time, 2),
                    'duration': round(seg.duration, 2)
                }
                
                # Add VAD info if configured
                if self.config.include_vad_details:
                    segment_data['vad_info'] = {
                        'speech_ratio': round(seg.vad_info['speech_ratio'], 2),
                        'silence_duration': round(seg.vad_info['silence_duration'], 2),
                        'trigger_reason': seg.vad_info['trigger_reason']
                    }
                
                # Add transcription results if available
                if result:
                    segment_data['transcription'] = {
                        'text': result.text,
                        'language': result.language,
                        'confidence': round(result.confidence, 3) if hasattr(result, 'confidence') else 0.0
                    }
                    
                    if result.translation:
                        segment_data['translation'] = result.translation
                    
                    if self.config.include_processing_times and hasattr(result, 'segment_info'):
                        segment_data['processing_time_ms'] = result.segment_info.get('processing_time_ms', 0)
                else:
                    segment_data['transcription'] = {
                        'text': '',
                        'language': 'unknown',
                        'confidence': 0.0
                    }
                    segment_data['translation'] = ''
                
                output['segments'].append(segment_data)
        
        # Statistics section
        if yaml_config.include_statistics:
            output['statistics'] = statistics
        
        return output
    
    def _save_yaml(self, output_file: str, data: Dict[str, Any]):
        """Save data to YAML file
        
        Args:
            output_file: Output file path
            data: Data to save
        """
        # Create output directory if needed
        output_dir = os.path.dirname(output_file)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)
        
        # Save to YAML
        with open(output_file, 'w', encoding='utf-8') as f:
            yaml.dump(data, f, 
                     default_flow_style=False, 
                     allow_unicode=True,
                     sort_keys=False,
                     width=120)
        
        self.logger.info(f"Results saved to: {output_file}")
    
    def _print_summary(self, stats: Dict[str, Any]):
        """Print processing summary
        
        Args:
            stats: Processing statistics
        """
        print("\n" + "="*60)
        print("Processing Summary")
        print("="*60)
        print(f"Total segments: {stats['total_segments']}")
        print(f"Successful segments: {stats['successful_segments']}")
        print(f"Total duration: {stats['total_duration']} seconds")
        print(f"Processing time: {stats['processing_time']} seconds")
        print(f"Processing speed: {stats['processing_speed']}x real-time")
        print(f"Average confidence: {stats['average_confidence']:.1%}")
        print(f"Device used: {stats['device_used']}")
        print("="*60)

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='Test MP3 file transcription and translation',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s test.mp3
  %(prog)s test.mp3 --output results.yaml
  %(prog)s test.mp3 --vad-aggressiveness 3 --language ja
  %(prog)s test.mp3 --whisper-model base --no-gpu
        """
    )
    
    # Required arguments
    parser.add_argument('input_file', 
                       help='Path to input MP3 file')
    
    # Optional arguments
    parser.add_argument('-o', '--output',
                       help='Output YAML file path (default: input_file.yaml)')
    
    # VAD parameters
    parser.add_argument('--vad-aggressiveness', type=int, choices=[0, 1, 2, 3],
                       help='VAD aggressiveness level (0-3, default: 2)')
    parser.add_argument('--min-segment-duration', type=float,
                       help='Minimum segment duration in seconds (default: 3.0)')
    parser.add_argument('--max-segment-duration', type=float,
                       help='Maximum segment duration in seconds (default: 15.0)')
    parser.add_argument('--min-pause-duration', type=float,
                       help='Minimum pause duration to trigger segmentation (default: 0.5)')
    
    # Model parameters
    parser.add_argument('--whisper-model', 
                       choices=['tiny', 'base', 'small', 'medium', 'large'],
                       help='Whisper model size (default: small)')
    parser.add_argument('--language', choices=['ja', 'en'],
                       help='Preferred language for transcription')
    
    # Performance parameters
    parser.add_argument('--no-gpu', action='store_true',
                       help='Disable GPU usage')
    
    # Output parameters
    parser.add_argument('--include-audio', action='store_true',
                       help='Include audio data in output (increases file size)')
    parser.add_argument('--quiet', action='store_true',
                       help='Disable progress display')
    parser.add_argument('--verbose', action='store_true',
                       help='Enable verbose logging')
    
    # Parse arguments
    args = parser.parse_args()
    
    # Create configuration from arguments
    config = TestToolConfig.from_args(vars(args))
    
    # Setup logging
    log_level = "DEBUG" if args.verbose else "INFO"
    log_file = None
    if config.log_to_file:
        log_file = os.path.splitext(args.input_file)[0] + '_processing.log'
    
    setup_logging(log_level, log_file)
    
    try:
        # Create and run test tool
        tool = MP3TestTool(config)
        tool.process_file(args.input_file, args.output)
        
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nProcessing interrupted by user", file=sys.stderr)
        sys.exit(130)
    except Exception as e:
        logging.exception("Unexpected error occurred")
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()