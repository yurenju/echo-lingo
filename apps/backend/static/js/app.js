// Echo Lingo - Main JavaScript
// Real-time translation frontend

console.log('Echo Lingo frontend loaded');

class TranslationClient {
    constructor() {
        this.eventSource = null;
        this.isRunning = false;
        this.initializeUI();
    }
    
    initializeUI() {
        // Get DOM elements
        this.toggleBtn = document.getElementById('toggleBtn');
        this.statusElement = document.getElementById('status');
        this.originalTextElement = document.getElementById('originalText');
        this.translatedTextElement = document.getElementById('translatedText');
        
        // Add event listeners
        this.toggleBtn.addEventListener('click', () => this.toggle());
        
        // Check initial status
        this.checkStatus();
    }
    
    async toggle() {
        if (this.isRunning) {
            await this.stop();
        } else {
            await this.start();
        }
    }
    
    async start() {
        try {
            console.log('Starting translation service...');
            const response = await fetch('/api/start', { method: 'POST' });
            const data = await response.json();
            
            if (response.ok) {
                console.log('Translation service started:', data);
                this.connectSSE();
                this.isRunning = true;
                this.updateUI('running');
            } else {
                console.error('Failed to start translation service:', data);
                this.updateUI('error');
            }
        } catch (error) {
            console.error('Error starting translation:', error);
            this.updateUI('error');
        }
    }
    
    async stop() {
        try {
            console.log('Stopping translation service...');
            const response = await fetch('/api/stop', { method: 'POST' });
            const data = await response.json();
            
            if (response.ok) {
                console.log('Translation service stopped:', data);
                this.disconnectSSE();
                this.isRunning = false;
                this.updateUI('stopped');
            } else {
                console.error('Failed to stop translation service:', data);
            }
        } catch (error) {
            console.error('Error stopping translation:', error);
        }
    }
    
    connectSSE() {
        console.log('Connecting to SSE endpoint...');
        this.eventSource = new EventSource('/api/translations');
        
        this.eventSource.onopen = () => {
            console.log('SSE connection opened');
        };
        
        this.eventSource.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                console.log('SSE message received:', data);
                
                if (data.type === 'transcription') {
                    // New transcription
                    this.displayTranslation(data);
                } else if (data.type === 'update') {
                    // Update to previous transcription
                    console.log(`Update for segment ${data.segment_id}, replacing ${data.replaces}`);
                    this.displayTranslation(data);
                } else if (data.type === 'partial') {
                    // Partial result (low confidence, still processing)
                    console.log(`Partial result for segment ${data.segment_id}: ${data.text}`);
                    this.displayTranslation(data);
                } else if (data.type === 'translation') {
                    // Legacy format support
                    this.displayTranslation(data);
                } else if (data.type === 'connected') {
                    console.log('SSE connection established');
                } else if (data.type === 'heartbeat') {
                    // Heartbeat - keep connection alive
                }
                
                // Log segment info if available
                if (data.segment_id) {
                    console.log(`Segment ${data.segment_id}: duration=${data.duration?.toFixed(2)}s, confidence=${data.confidence?.toFixed(2)}`);
                }
            } catch (error) {
                console.error('Error parsing SSE data:', error);
            }
        };
        
        this.eventSource.onerror = (error) => {
            console.error('SSE connection error:', error);
            this.updateUI('error');
        };
    }
    
    disconnectSSE() {
        if (this.eventSource) {
            console.log('Disconnecting SSE...');
            this.eventSource.close();
            this.eventSource = null;
        }
    }
    
    displayTranslation(data) {
        // Handle different data formats
        const originalText = data.original || data.text;
        const translatedText = data.translated || data.translation;
        
        // Update original text
        if (originalText) {
            this.originalTextElement.textContent = originalText;
        }
        
        // Update translated text
        if (translatedText) {
            this.translatedTextElement.textContent = translatedText;
        }
        
        console.log('Translation displayed:', {
            original: originalText,
            translated: translatedText,
            language: data.language
        });
    }
    
    updateUI(status) {
        console.log('Updating UI status:', status);
        
        switch(status) {
            case 'running':
                this.statusElement.textContent = '連線中';
                this.statusElement.className = 'status-connected';
                this.toggleBtn.textContent = '停止';
                this.toggleBtn.disabled = false;
                break;
                
            case 'stopped':
                this.statusElement.textContent = '未連線';
                this.statusElement.className = 'status-disconnected';
                this.toggleBtn.textContent = '開始';
                this.toggleBtn.disabled = false;
                break;
                
            case 'error':
                this.statusElement.textContent = '連線錯誤';
                this.statusElement.className = 'status-error';
                this.toggleBtn.disabled = false;
                break;
                
            case 'connecting':
                this.statusElement.textContent = '連線中...';
                this.statusElement.className = 'status-connecting';
                this.toggleBtn.disabled = true;
                break;
        }
    }
    
    async checkStatus() {
        try {
            const response = await fetch('/api/status');
            const data = await response.json();
            
            console.log('Current status:', data);
            
            // Log segment tracking statistics if available
            if (data.segment_tracking) {
                console.log('Segment tracking stats:', {
                    totalSegments: data.segment_tracking.total_segments,
                    totalUpdates: data.segment_tracking.total_updates,
                    duplicatesFiltered: data.segment_tracking.total_duplicates,
                    activeSegments: data.segment_tracking.active_segments
                });
            }
            
            if (data.running) {
                this.connectSSE();
                this.isRunning = true;
                this.updateUI('running');
            } else {
                this.isRunning = false;
                this.updateUI('stopped');
            }
        } catch (error) {
            console.error('Failed to check status:', error);
            this.updateUI('error');
        }
    }
}

// Initialize application when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    console.log('DOM ready - initializing TranslationClient');
    new TranslationClient();
});