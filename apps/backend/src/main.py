#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Flask backend server for Echo Lingo
Provides REST API and SSE for real-time translation
"""

from flask import Flask, Response, jsonify, request, send_from_directory
from flask_cors import CORS
import os
import json
import queue
import threading
import time
import logging
import signal
import sys
from translator_service import TranslatorService

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize Flask app with static folder
app = Flask(__name__, static_folder='../static')
# CORS only for local access
CORS(app, origins=['http://127.0.0.1:8000', 'http://localhost:8000'])

# Global instances
translator = None
result_queue = queue.Queue(maxsize=100)
clients = []  # Track SSE clients

def initialize_translator():
    """Initialize translator service"""
    global translator
    try:
        logger.info("Initializing translator service...")
        translator = TranslatorService()
        translator.result_queue = result_queue
        logger.info("Translator service initialized successfully")
        return True
    except Exception as e:
        logger.error(f"Failed to initialize translator: {e}")
        return False

# Static file serving routes
@app.route('/')
def index():
    """Serve the main HTML page"""
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/<path:path>')
def static_files(path):
    """Serve static files (CSS, JS, etc.)"""
    # Skip API routes
    if path.startswith('api/'):
        return "Not Found", 404
    # Check if it's a directory, serve index.html
    file_path = os.path.join(app.static_folder, path)
    if os.path.isdir(file_path):
        return send_from_directory(file_path, 'index.html')
    # Serve the requested file
    return send_from_directory(app.static_folder, path)

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "service": "Echo Lingo Backend",
        "translator_initialized": translator is not None
    })

@app.route('/api/start', methods=['POST'])
def start_translation():
    """Start translation service"""
    global translator
    
    if translator is None:
        if not initialize_translator():
            return jsonify({
                "status": "error",
                "message": "Failed to initialize translator service"
            }), 500
    
    if not translator.running:
        translator.start()
        return jsonify({
            "status": "started",
            "message": "Translation service started successfully"
        })
    else:
        return jsonify({
            "status": "already_running",
            "message": "Translation service is already running"
        })

@app.route('/api/stop', methods=['POST'])
def stop_translation():
    """Stop translation service"""
    if translator and translator.running:
        translator.stop()
        return jsonify({
            "status": "stopped",
            "message": "Translation service stopped successfully"
        })
    else:
        return jsonify({
            "status": "not_running",
            "message": "Translation service is not running"
        })

@app.route('/api/status', methods=['GET'])
def get_status():
    """Get service status"""
    status = {
        "running": translator.running if translator else False,
        "initialized": translator is not None,
        "queue_size": result_queue.qsize(),
        "connected_clients": len(clients)
    }
    
    # Add segment tracking statistics if available
    if translator and hasattr(translator, 'segment_tracker'):
        status["segment_tracking"] = translator.segment_tracker.get_statistics()
    
    return jsonify(status)

@app.route('/api/translations')
def translation_stream():
    """SSE endpoint for streaming translations"""
    def generate():
        """Generator function for SSE"""
        client_queue = queue.Queue()
        clients.append(client_queue)
        
        try:
            # Send initial connection message
            yield f"data: {json.dumps({'type': 'connected', 'message': 'SSE connection established'})}\n\n"
            
            # Start forwarding results to all clients
            if len(clients) == 1:  # First client
                threading.Thread(target=broadcast_results, daemon=True).start()
            
            while True:
                try:
                    # Get result from client queue with timeout for heartbeat
                    result = client_queue.get(timeout=30)
                    yield f"data: {json.dumps(result)}\n\n"
                except queue.Empty:
                    # Send heartbeat to keep connection alive
                    yield f"data: {json.dumps({'type': 'heartbeat', 'timestamp': time.time()})}\n\n"
        except GeneratorExit:
            # Client disconnected
            clients.remove(client_queue)
            logger.info("SSE client disconnected")
    
    return Response(
        generate(),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no'  # Disable Nginx buffering
        }
    )

def broadcast_results():
    """Broadcast results from translator to all SSE clients"""
    while True:
        try:
            # Get result from translator
            result = result_queue.get(timeout=1)
            
            # Ensure result is a dict and has required fields
            if isinstance(result, dict):
                # Ensure type field exists (transcription, update, or heartbeat)
                if 'type' not in result:
                    result['type'] = 'transcription'
                
                # Add timestamp if not present
                if 'timestamp' not in result:
                    result['timestamp'] = time.time()
                
                # Log update events for debugging
                if result.get('type') == 'update' and result.get('replaces'):
                    logger.debug(f"Broadcasting update for segment {result.get('segment_id')} replacing {result.get('replaces')}")
                
                # Format SSE event based on type
                event_data = {
                    'type': result.get('type', 'transcription'),
                    'segment_id': result.get('segment_id'),
                    'language': result.get('language'),
                    'text': result.get('text'),
                    'translation': result.get('translation'),
                    'timestamp': result.get('timestamp'),
                    'duration': result.get('duration'),
                    'confidence': result.get('confidence'),
                }
                
                # Add optional fields
                if result.get('replaces'):
                    event_data['replaces'] = result['replaces']
                
                if result.get('segment_info'):
                    event_data['segment_info'] = result['segment_info']
            else:
                # Fallback for non-dict results
                event_data = {'type': 'message', 'data': str(result), 'timestamp': time.time()}
            
            # Send to all connected clients
            for client_queue in clients[:]:  # Copy list to avoid modification during iteration
                try:
                    client_queue.put_nowait(event_data)
                except queue.Full:
                    logger.warning("Client queue full, skipping")
                except:
                    # Client might have disconnected
                    pass
        except queue.Empty:
            continue
        except Exception as e:
            logger.error(f"Broadcast error: {e}")

def signal_handler(sig, frame):
    """Handle shutdown signals"""
    logger.info("Shutting down gracefully...")
    if translator:
        translator.cleanup()
    sys.exit(0)

# Register signal handlers
signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

if __name__ == "__main__":
    logger.info("Starting Echo Lingo Backend Server...")
    
    # Initialize translator on startup (optional, can be lazy-loaded)
    # initialize_translator()
    
    # Run Flask app - bind to localhost only for security
    app.run(
        host="127.0.0.1",  # Only local access
        port=8000,
        debug=False,  # Set to False in production
        threaded=True  # Enable threading for SSE
    )