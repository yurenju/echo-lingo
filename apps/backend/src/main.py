#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Flask backend server for Echo Lingo
Provides REST API and SSE for real-time translation
"""

from flask import Flask, Response, jsonify, request
from flask_cors import CORS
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

# Initialize Flask app
app = Flask(__name__)
CORS(app)  # Required for Electron frontend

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
    return jsonify({
        "running": translator.running if translator else False,
        "initialized": translator is not None,
        "queue_size": result_queue.qsize()
    })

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
            
            # Send to all connected clients
            for client_queue in clients[:]:  # Copy list to avoid modification during iteration
                try:
                    client_queue.put_nowait(result)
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
    
    # Run Flask app
    app.run(
        host="0.0.0.0",
        port=8000,
        debug=False,  # Set to False in production
        threaded=True  # Enable threading for SSE
    )