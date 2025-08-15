// Echo Lingo - Main JavaScript
// Real-time translation frontend

console.log('Echo Lingo frontend loaded');

// 翻譯歷史管理系統
class TranslationHistory {
    constructor() {
        this.sentences = new Map(); // segment_id -> sentence data
        this.displayOrder = []; // 顯示順序的 segment_id 陣列
        this.maxDisplaySentences = 5; // 最多顯示 5 個句子
        this.historyListElement = document.getElementById('translationHistoryList');
        this.sentenceTemplate = document.getElementById('sentenceTemplate');
        this.emptyStateElement = null;
        
        this.initializeHistoryList();
    }
    
    initializeHistoryList() {
        // 保存空狀態元素的參考
        this.emptyStateElement = this.historyListElement.querySelector('.empty-state');
    }
    
    addNewSentence(data) {
        const segmentId = data.segment_id;
        if (!segmentId) {
            console.warn('No segment_id provided for new sentence');
            return;
        }
        
        // 創建句子數據
        const sentenceData = {
            segment_id: segmentId,
            original_text: data.text || data.original || '',
            translated_text: data.translation || data.translated || '',
            confidence: data.confidence || 0,
            is_partial: data.partial || data.type === 'partial',
            type: data.type,
            timestamp: data.timestamp || Date.now()
        };
        
        // 存儲句子數據
        this.sentences.set(segmentId, sentenceData);
        this.displayOrder.push(segmentId);
        
        // 檢查是否超過最大顯示數量，移除最舊的句子
        while (this.displayOrder.length > this.maxDisplaySentences) {
            const oldestId = this.displayOrder.shift();
            this.removeOldestSentence(oldestId);
        }
        
        // 創建並添加 DOM 元素
        this.createSentenceElement(sentenceData);
        
        // 隱藏空狀態
        this.hideEmptyState();
        
        console.log(`Added new sentence: ${segmentId} (total: ${this.displayOrder.length})`);
    }
    
    updateExistingSentence(data) {
        const replacedId = data.replaces;
        const newSegmentId = data.segment_id;
        
        if (!replacedId || !this.sentences.has(replacedId)) {
            console.warn(`Cannot find sentence to replace: ${replacedId}`);
            return;
        }
        
        // 更新句子數據
        const existingSentence = this.sentences.get(replacedId);
        existingSentence.original_text = data.text || data.original || existingSentence.original_text;
        existingSentence.translated_text = data.translation || data.translated || existingSentence.translated_text;
        existingSentence.confidence = data.confidence || existingSentence.confidence;
        existingSentence.is_partial = data.partial || data.type === 'partial';
        existingSentence.type = data.type;
        
        // 如果 segment_id 改變，更新映射
        if (newSegmentId && newSegmentId !== replacedId) {
            this.sentences.delete(replacedId);
            this.sentences.set(newSegmentId, existingSentence);
            existingSentence.segment_id = newSegmentId;
            
            // 更新顯示順序
            const index = this.displayOrder.indexOf(replacedId);
            if (index !== -1) {
                this.displayOrder[index] = newSegmentId;
            }
        }
        
        // 更新 DOM 元素
        this.updateSentenceElement(replacedId, existingSentence, newSegmentId);
        
        console.log(`Updated sentence: ${replacedId} -> ${newSegmentId || replacedId}`);
    }
    
    createSentenceElement(sentenceData) {
        // 克隆模板
        const template = this.sentenceTemplate.content.cloneNode(true);
        const sentenceElement = template.querySelector('.sentence-item');
        
        // 設置數據屬性
        sentenceElement.setAttribute('data-segment-id', sentenceData.segment_id);
        
        // 設置文本內容
        const originalSpan = sentenceElement.querySelector('.sentence-original .sentence-text');
        const translatedSpan = sentenceElement.querySelector('.sentence-translated .sentence-text');
        
        originalSpan.textContent = sentenceData.original_text;
        translatedSpan.textContent = sentenceData.translated_text;
        
        // 設置信心度樣式
        this.applySentenceStyle(sentenceElement, sentenceData);
        
        // 添加到歷史列表
        this.historyListElement.appendChild(sentenceElement);
        
        // 觸發更新動畫
        this.triggerUpdateAnimation(sentenceElement);
    }
    
    updateSentenceElement(oldSegmentId, sentenceData, newSegmentId) {
        const segmentId = newSegmentId || oldSegmentId;
        const sentenceElement = this.findSentenceElement(oldSegmentId);
        
        if (!sentenceElement) {
            console.warn(`Cannot find sentence element: ${oldSegmentId}`);
            return;
        }
        
        // 更新數據屬性
        if (newSegmentId && newSegmentId !== oldSegmentId) {
            sentenceElement.setAttribute('data-segment-id', newSegmentId);
        }
        
        // 更新文本內容
        const originalSpan = sentenceElement.querySelector('.sentence-original .sentence-text');
        const translatedSpan = sentenceElement.querySelector('.sentence-translated .sentence-text');
        
        originalSpan.textContent = sentenceData.original_text;
        translatedSpan.textContent = sentenceData.translated_text;
        
        // 重新應用樣式
        this.applySentenceStyle(sentenceElement, sentenceData);
        
        // 觸發更新動畫
        this.triggerUpdateAnimation(sentenceElement);
    }
    
    applySentenceStyle(element, sentenceData) {
        // 清除現有的信心度樣式
        element.classList.remove('low-confidence', 'high-confidence');
        
        // 根據信心度添加樣式
        if (sentenceData.is_partial || sentenceData.confidence < 0.5) {
            element.classList.add('low-confidence');
        } else {
            element.classList.add('high-confidence');
        }
    }
    
    triggerUpdateAnimation(element) {
        // 添加更新動畫樣式
        element.classList.add('sentence-updated');
        
        // 一段時間後移除動畫樣式
        setTimeout(() => {
            element.classList.remove('sentence-updated');
        }, 1000);
    }
    
    findSentenceElement(segmentId) {
        return this.historyListElement.querySelector(`[data-segment-id="${segmentId}"]`);
    }
    
    hideEmptyState() {
        if (this.emptyStateElement) {
            this.emptyStateElement.style.display = 'none';
        }
    }
    
    showEmptyState() {
        if (this.emptyStateElement) {
            this.emptyStateElement.style.display = 'block';
        }
    }
    
    removeOldestSentence(segmentId) {
        // 從數據結構中移除
        this.sentences.delete(segmentId);
        
        // 從 DOM 中移除對應元素
        const sentenceElement = this.findSentenceElement(segmentId);
        if (sentenceElement) {
            sentenceElement.remove();
            console.log(`Removed oldest sentence: ${segmentId}`);
        }
    }
    
    clearHistory() {
        this.sentences.clear();
        this.displayOrder = [];
        
        // 清除所有句子元素
        const sentenceElements = this.historyListElement.querySelectorAll('.sentence-item');
        sentenceElements.forEach(element => element.remove());
        
        // 顯示空狀態
        this.showEmptyState();
        
        console.log('Translation history cleared');
    }
    
    getStatistics() {
        return {
            totalSentences: this.sentences.size,
            displayOrder: this.displayOrder.length,
            partialSentences: Array.from(this.sentences.values()).filter(s => s.is_partial).length,
            maxDisplay: this.maxDisplaySentences
        };
    }
}

class TranslationClient {
    constructor() {
        this.eventSource = null;
        this.isRunning = false;
        this.translationHistory = new TranslationHistory();
        this.initializeUI();
    }
    
    initializeUI() {
        // Get DOM elements
        this.toggleBtn = document.getElementById('toggleBtn');
        this.statusElement = document.getElementById('status');
        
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
                this.translationHistory.clearHistory();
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
        // 使用新的歷史管理系統
        if (data.replaces && data.type === 'update') {
            // 更新現有句子
            this.translationHistory.updateExistingSentence(data);
        } else {
            // 添加新句子
            this.translationHistory.addNewSentence(data);
        }
        
        // 記錄統計訊息
        const stats = this.translationHistory.getStatistics();
        console.log('Translation displayed:', {
            segment_id: data.segment_id,
            type: data.type,
            original: data.text || data.original,
            translated: data.translation || data.translated,
            language: data.language,
            confidence: data.confidence,
            replaces: data.replaces,
            stats: stats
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