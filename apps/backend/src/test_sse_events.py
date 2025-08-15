#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Test script for SSE event format and API updates
"""

import json
import queue
import time
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_event_formats():
    """Test different SSE event formats"""
    print("Testing SSE event formats...\n")
    
    # Simulate result queue
    result_queue = queue.Queue()
    
    # Test 1: New transcription event
    transcription_event = {
        "type": "transcription",
        "segment_id": "seg_1234567890_abcd",
        "language": "ja",
        "text": "こんにちは、世界",
        "translation": "你好，世界",
        "timestamp": time.time(),
        "duration": 3.5,
        "confidence": 0.92,
        "segment_info": {
            "duration": 3.5,
            "samples": 56000,
            "segments": 2
        }
    }
    
    print("1. Transcription Event:")
    print(json.dumps(transcription_event, indent=2))
    
    # Test 2: Update event (replacing previous)
    update_event = {
        "type": "update",
        "segment_id": "seg_1234567895_efgh",
        "language": "ja",
        "text": "こんにちは、世界。今日はいい天気ですね。",
        "translation": "你好，世界。今天天氣真好。",
        "timestamp": time.time(),
        "duration": 5.2,
        "confidence": 0.95,
        "replaces": "seg_1234567890_abcd",  # References previous segment
        "segment_info": {
            "duration": 5.2,
            "samples": 83200,
            "segments": 3
        }
    }
    
    print("\n2. Update Event (replaces previous):")
    print(json.dumps(update_event, indent=2))
    
    # Test 3: Heartbeat event
    heartbeat_event = {
        "type": "heartbeat",
        "timestamp": time.time()
    }
    
    print("\n3. Heartbeat Event:")
    print(json.dumps(heartbeat_event, indent=2))
    
    # Test 4: Connected event
    connected_event = {
        "type": "connected",
        "message": "SSE connection established",
        "timestamp": time.time()
    }
    
    print("\n4. Connected Event:")
    print(json.dumps(connected_event, indent=2))
    
    return True

def test_api_response_format():
    """Test API response formats"""
    print("\n\nTesting API response formats...\n")
    
    # Test 1: Status response with segment tracking
    status_response = {
        "running": True,
        "initialized": True,
        "queue_size": 3,
        "connected_clients": 2,
        "segment_tracking": {
            "total_segments": 42,
            "total_updates": 15,
            "total_duplicates": 8,
            "active_segments": 10,
            "active_results": 10,
            "overlap_segments": 5
        }
    }
    
    print("1. Status API Response:")
    print(json.dumps(status_response, indent=2))
    
    # Test 2: Start response
    start_response = {
        "status": "started",
        "message": "Translation service started successfully"
    }
    
    print("\n2. Start API Response:")
    print(json.dumps(start_response, indent=2))
    
    # Test 3: Stop response
    stop_response = {
        "status": "stopped",
        "message": "Translation service stopped successfully"
    }
    
    print("\n3. Stop API Response:")
    print(json.dumps(stop_response, indent=2))
    
    return True

def validate_event_structure(event):
    """Validate SSE event structure"""
    required_fields = {
        "transcription": ["type", "segment_id", "language", "text", "translation", "timestamp"],
        "update": ["type", "segment_id", "language", "text", "translation", "timestamp", "replaces"],
        "heartbeat": ["type", "timestamp"],
        "connected": ["type", "message"]
    }
    
    event_type = event.get("type")
    if event_type not in required_fields:
        return False, f"Unknown event type: {event_type}"
    
    for field in required_fields[event_type]:
        if field not in event:
            return False, f"Missing required field '{field}' for {event_type} event"
    
    return True, "Valid"

def test_event_validation():
    """Test event validation"""
    print("\n\nTesting event validation...\n")
    
    test_events = [
        {
            "type": "transcription",
            "segment_id": "seg_123",
            "language": "ja",
            "text": "Test",
            "translation": "測試",
            "timestamp": time.time()
        },
        {
            "type": "update",
            "segment_id": "seg_124",
            "language": "ja",
            "text": "Test update",
            "translation": "測試更新",
            "timestamp": time.time(),
            "replaces": "seg_123"
        },
        {
            "type": "heartbeat",
            "timestamp": time.time()
        },
        {
            "type": "invalid",  # Invalid type
            "data": "test"
        },
        {
            "type": "transcription",
            # Missing required fields
            "text": "Incomplete"
        }
    ]
    
    for i, event in enumerate(test_events, 1):
        valid, message = validate_event_structure(event)
        status = "PASS" if valid else "FAIL"
        print(f"Event {i}: {status} - {message}")
        if not valid:
            print(f"  Event: {json.dumps(event)}")
    
    print("\nEvent validation tests completed!")

if __name__ == "__main__":
    print("=== SSE Event Format Tests ===\n")
    
    # Run tests
    test_event_formats()
    test_api_response_format()
    test_event_validation()
    
    print("\n=== All tests completed! ===")