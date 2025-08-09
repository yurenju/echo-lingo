#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Non-interactive system check tool
Return value: 0 = all passed, 1 = has errors
"""

import sys
import json
import os
from colorama import init, Fore, Style

init()  # Windows color support

class SystemChecker:
    def __init__(self):
        self.results = []
        
    def check_python(self):
        """Check Python version"""
        import sys
        version = sys.version
        passed = sys.version_info >= (3, 10)
        return {
            "name": "Python Version",
            "passed": passed,
            "info": version.split()[0],
            "required": "3.10+"
        }
    
    def check_cuda(self):
        """Check CUDA and GPU availability"""
        try:
            import torch
            if torch.cuda.is_available():
                device_name = torch.cuda.get_device_name(0)
                # Check specifically for RTX 5090
                is_5090 = "5090" in device_name
                return {
                    "name": "CUDA/GPU",
                    "passed": True,
                    "info": f"{device_name} (VRAM: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f}GB)",
                    "cuda_version": torch.version.cuda,
                    "pytorch_version": torch.__version__,
                    "is_rtx_5090": is_5090
                }
            return {
                "name": "CUDA/GPU",
                "passed": False,
                "info": "No CUDA device found"
            }
        except ImportError:
            return {
                "name": "CUDA/GPU",
                "passed": False,
                "info": "PyTorch not installed"
            }
    
    def check_models(self):
        """Check model loading capabilities"""
        results = []
        
        # Check Whisper
        try:
            import whisper
            results.append({"model": "Whisper", "passed": True})
        except ImportError:
            results.append({"model": "Whisper", "passed": False, "error": "Not installed"})
        
        # Check Transformers
        try:
            from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
            results.append({"model": "NLLB/Transformers", "passed": True})
        except ImportError:
            results.append({"model": "NLLB/Transformers", "passed": False, "error": "Not installed"})
        
        return {
            "name": "ML Models",
            "passed": all(r["passed"] for r in results),
            "details": results
        }
    
    def check_audio(self):
        """Check audio devices"""
        try:
            import pyaudiowpatch as pyaudio
            p = pyaudio.PyAudio()
            device_count = p.get_device_count()
            
            # Find loopback device
            has_loopback = False
            loopback_device = None
            mic_device = None
            
            for i in range(device_count):
                info = p.get_device_info_by_index(i)
                if info.get('maxInputChannels', 0) > 0:
                    device_name = info.get('name', '')
                    if 'loopback' in device_name.lower():
                        has_loopback = True
                        loopback_device = device_name
                    elif 'microphone' in device_name.lower() and not mic_device:
                        mic_device = device_name
            
            p.terminate()
            
            result = {
                "name": "Audio Devices",
                "passed": True,
                "device_count": device_count,
                "has_loopback": has_loopback
            }
            
            if loopback_device:
                result["loopback_device"] = loopback_device
            if mic_device:
                result["microphone_device"] = mic_device
                
            return result
        except ImportError:
            return {
                "name": "Audio Devices", 
                "passed": False,
                "info": "PyAudioWPatch not installed"
            }
        except Exception as e:
            return {
                "name": "Audio Devices",
                "passed": False,
                "info": f"Error: {str(e)}"
            }
    
    def check_flask(self):
        """Check Flask and web dependencies"""
        results = []
        
        try:
            import flask
            from importlib.metadata import version
            results.append({"package": "Flask", "passed": True, "version": version('flask')})
        except ImportError:
            results.append({"package": "Flask", "passed": False})
        
        try:
            import flask_cors
            results.append({"package": "Flask-CORS", "passed": True})
        except ImportError:
            results.append({"package": "Flask-CORS", "passed": False})
        
        return {
            "name": "Web Framework",
            "passed": all(r["passed"] for r in results),
            "details": results
        }
    
    def run_all_checks(self):
        """Run all system checks"""
        checks = [
            self.check_python(),
            self.check_cuda(),
            self.check_models(),
            self.check_audio(),
            self.check_flask()
        ]
        
        # Output results
        print("=" * 60)
        print("Echo Lingo Backend - System Check")
        print("=" * 60)
        
        all_passed = True
        for check in checks:
            status = f"{Fore.GREEN}[PASS]{Style.RESET_ALL}" if check["passed"] else f"{Fore.RED}[FAIL]{Style.RESET_ALL}"
            print(f"{status} {check['name']}")
            
            # Detailed info
            if "info" in check:
                print(f"  → {check['info']}")
            
            # Special handling for different check types
            if check["name"] == "CUDA/GPU" and check["passed"]:
                if "is_rtx_5090" in check and check["is_rtx_5090"]:
                    print(f"  {Fore.YELLOW}→ RTX 5090 detected, using nightly PyTorch{Style.RESET_ALL}")
                print(f"  → CUDA: {check.get('cuda_version', 'N/A')}")
                print(f"  → PyTorch: {check.get('pytorch_version', 'N/A')}")
            
            if check["name"] == "ML Models" and "details" in check:
                for model in check["details"]:
                    model_status = "✓" if model["passed"] else "✗"
                    error_msg = f" ({model.get('error', '')})" if not model["passed"] else ""
                    print(f"  {model_status} {model['model']}{error_msg}")
            
            if check["name"] == "Audio Devices" and check["passed"]:
                print(f"  → Found {check.get('device_count', 0)} devices")
                if check.get('has_loopback'):
                    print(f"  → Loopback: {check.get('loopback_device', 'Available')}")
                else:
                    print(f"  {Fore.YELLOW}→ No loopback device (system audio capture may not work){Style.RESET_ALL}")
                if 'microphone_device' in check:
                    print(f"  → Microphone: {check['microphone_device']}")
            
            if check["name"] == "Web Framework" and "details" in check:
                for pkg in check["details"]:
                    pkg_status = "✓" if pkg["passed"] else "✗"
                    version = f" v{pkg.get('version', '')}" if pkg.get('version') else ""
                    print(f"  {pkg_status} {pkg['package']}{version}")
            
            if not check["passed"]:
                all_passed = False
        
        print("=" * 60)
        if all_passed:
            print(f"{Fore.GREEN}All checks passed! Backend is ready to run.{Style.RESET_ALL}")
        else:
            print(f"{Fore.RED}Some checks failed. Please install missing dependencies:{Style.RESET_ALL}")
            print(f"{Fore.YELLOW}Run: pip install -r requirements.txt{Style.RESET_ALL}")
        
        # Also output JSON format for programmatic processing
        output_file = "check_results.json"
        with open(output_file, "w", encoding='utf-8') as f:
            json.dump(checks, f, indent=2, ensure_ascii=False)
        print(f"\nDetailed results saved to: {output_file}")
        
        return 0 if all_passed else 1

if __name__ == "__main__":
    checker = SystemChecker()
    sys.exit(checker.run_all_checks())