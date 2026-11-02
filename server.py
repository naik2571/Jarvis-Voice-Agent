from fastapi import FastAPI, Form, File, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from typing import Optional
from orchestrator import HybridOrchestrator
import os
import sys
import os
from dotenv import load_dotenv

# --- DYNAMIC PORTABILITY ENGINE ---
# This ensures Jarvis dynamically finds his files whether he is running as a raw Python script
# or if a customer is running him as a compiled .exe file on a brand new PC!
if getattr(sys, 'frozen', False):
    # If running as compiled .exe, look for .env in the folder where the .exe is located
    exe_dir = os.path.dirname(sys.executable)
    load_dotenv(os.path.join(exe_dir, '.env'))
    # PyInstaller extracts internal files (like the web UI) to a secret temporary _MEIPASS folder
    internal_dir = sys._MEIPASS
else:
    # If running as raw python script, use normal directories
    exe_dir = os.path.dirname(os.path.abspath(__file__))
    load_dotenv(os.path.join(exe_dir, '.env'))
    internal_dir = exe_dir


CORRECT_PIN = os.getenv("JARVIS_PIN", "1234")

app = FastAPI()
orchestrator = HybridOrchestrator()

# Create and Mount a Media folder so Jarvis can send files to the phone
media_dir = os.path.join(internal_dir, "media")
os.makedirs(media_dir, exist_ok=True)
app.mount("/media", StaticFiles(directory=media_dir), name="media")

# Modern Gemini-Style UI
HTML_CONTENT = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>Jarvis AI</title>
    <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
    <style>
        :root {
            --bg: #111113;
            --surface: #1e1e22;
            --surface-hover: #2a2a30;
            --accent: #0A84FF;
            --text-main: #f5f5f7;
            --text-muted: #98989d;
            --danger: #FF453A;
            --border: rgba(255, 255, 255, 0.1);
        }
        
        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
            font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            -webkit-tap-highlight-color: transparent;
        }

        body, html {
            background-color: var(--bg);
            color: var(--text-main);
            height: 100%;
            overflow: hidden;
        }

        /* Glassmorphism Header */
        .header-title {
            font-size: 18px;
            font-weight: 600;
            flex: 1;
            text-align: center;
        }

        .header {
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            height: 60px;
            background: rgba(30, 30, 34, 0.7);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border-bottom: 1px solid var(--border);
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0 15px;
            z-index: 100;
        }
        
        .header-title {
            font-size: 18px;
            font-weight: 600;
            letter-spacing: -0.5px;
        }
        
        .settings-btn {
            position: absolute;
            left: 15px;
            background: none;
            border: none;
            color: var(--text-main);
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 8px;
            border-radius: 50%;
            transition: background 0.2s;
        }
        
        .settings-btn:active {
            background: var(--surface-hover);
        }

        /* Chat Area */
        #chat-container {
            height: calc(100% - 140px);
            margin-top: 60px;
            overflow-y: auto;
            padding: 20px;
            display: flex;
            flex-direction: column;
            gap: 16px;
        }

        /* Bubbles */
        .message-row {
            display: flex;
            width: 100%;
            animation: fadeIn 0.3s ease-out;
        }
        
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(10px); }
            to { opacity: 1; transform: translateY(0); }
        }

        .msg-user { justify-content: flex-end; }
        .msg-ai { justify-content: flex-start; }

        .timestamp {
            font-size: 11px;
            color: #888;
            margin-top: 4px;
        }
        .timestamp-user {
            text-align: right;
            margin-right: 5px;
        }
        .timestamp-ai {
            text-align: left;
            margin-left: 5px;
        }


        .bubble {
            /* max-width moved to wrapper */
            padding: 12px 16px;
            border-radius: 20px;
            font-size: 16px;
            line-height: 1.5;
            word-wrap: break-word;
        }

        .bubble-user {
            background-color: var(--accent);
            color: white;
            border-bottom-right-radius: 4px;
        }

        .bubble-ai {
            background-color: var(--surface);
            color: var(--text-main);
            border-bottom-left-radius: 4px;
        }
        
        .bubble-ai pre {
            background: #000;
            padding: 12px;
            border-radius: 12px;
            overflow-x: auto;
            margin: 10px 0;
            border: 1px solid var(--border);
        }
        .bubble-ai code {
            font-family: monospace;
            font-size: 13px;
        }

        /* Bottom Input Area */
        .bottom-bar {
            position: fixed;
            bottom: 0;
            left: 0;
            width: 100%;
            background: rgba(30, 30, 34, 0.85);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border-top: 1px solid var(--border);
            padding: 10px 8px 15px 8px;
            display: flex;
            flex-direction: column;
            gap: 10px;
        }

        /* Image Preview Widget */
        #image-preview-widget {
            display: none;
            position: relative;
            width: 60px;
            height: 60px;
            border-radius: 12px;
            overflow: hidden;
            border: 2px solid var(--accent);
            margin-bottom: -5px;
        }
        #image-preview-widget img {
            width: 100%;
            height: 100%;
            object-fit: cover;
        }
        #clear-img-btn {
            position: absolute;
            top: 2px;
            right: 2px;
            background: rgba(0,0,0,0.7);
            color: white;
            border: none;
            border-radius: 50%;
            width: 20px;
            height: 20px;
            font-size: 12px;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
        }

        /* Controls Row */
        .controls-row {
            display: flex;
            gap: 6px;
            align-items: center;
        }

        /* Input Field */
        #command {
            flex: 1;
            min-width: 0;
            width: 100%;
            background: var(--surface);
            border: 1px solid var(--border);
            color: var(--text-main);
            padding: 12px 16px;
            border-radius: 24px;
            font-size: 16px;
            outline: none;
            transition: border 0.2s;
            resize: none;
            overflow-y: hidden;
            line-height: 20px;
            min-height: 44px;
            max-height: 120px;
            box-sizing: border-box;
        }
        #command:focus {
            border-color: var(--accent);
        }

        /* Icon Buttons */
        .icon-btn {
            flex-shrink: 0;
            background: var(--surface);
            border: none;
            color: var(--text-main);
            width: 42px;
            height: 42px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
            transition: all 0.2s;
        }
        .icon-btn:active {
            transform: scale(0.92);
        }
        .icon-btn.primary {
            background: var(--accent);
            color: white;
        }
        .icon-btn.danger {
            background: var(--surface);
            color: var(--danger);
        }

        /* Mic Pulsing */
        @keyframes pulseMic {
            0% { box-shadow: 0 0 0 0 rgba(255, 69, 58, 0.6); }
            70% { box-shadow: 0 0 0 15px rgba(255, 69, 58, 0); }
            100% { box-shadow: 0 0 0 0 rgba(255, 69, 58, 0); }
        }
        .recording {
            animation: pulseMic 1.5s infinite;
            background: var(--danger) !important;
            color: white !important;
        }

        /* Glass Modal */
        .modal-overlay {
            display: none;
            position: fixed;
            top: 0; left: 0; width: 100%; height: 100%;
            background: rgba(0,0,0,0.5);
            backdrop-filter: blur(8px);
            -webkit-backdrop-filter: blur(8px);
            z-index: 2000;
            justify-content: center;
            align-items: flex-end;
        }
        .modal-content {
            background: rgba(30, 30, 34, 0.95);
            width: 100%;
            border-top-left-radius: 24px;
            border-top-right-radius: 24px;
            padding: 25px;
            padding-bottom: 50px;
            border-top: 1px solid var(--border);
            animation: slideUp 0.3s cubic-bezier(0.16, 1, 0.3, 1);
        }
        @keyframes slideUp {
            from { transform: translateY(100%); }
            to { transform: translateY(0); }
        }

        .modal-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 25px;
        }
        
        .modal-title { font-size: 20px; font-weight: 600; }
        .modal-close { background: none; border: none; color: var(--text-muted); font-size: 16px; cursor: pointer; font-weight: 500;}

        /* Toggle Switches */
        .setting-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 15px 0;
            border-bottom: 1px solid var(--border);
        }
        .setting-row:last-child { border-bottom: none; }
        .setting-label { font-size: 16px; }
        .setting-label.danger { color: var(--danger); }

        .toggle-switch {
            position: relative;
            display: inline-block;
            width: 50px;
            height: 30px;
        }
        .toggle-switch input { opacity: 0; width: 0; height: 0; }
        .slider {
            position: absolute; cursor: pointer; top: 0; left: 0; right: 0; bottom: 0;
            background-color: rgba(255,255,255,0.1); transition: .3s; border-radius: 30px;
        }
        .slider:before {
            position: absolute; content: ""; height: 26px; width: 26px; left: 2px; bottom: 2px;
            background-color: white; transition: .3s; border-radius: 50%;
            box-shadow: 0 2px 4px rgba(0,0,0,0.2);
        }
        input:checked + .slider { background-color: var(--accent); }
        input:checked + .slider:before { transform: translateX(20px); }
        #toggle-safe-mode:checked + .slider { background-color: var(--danger); }

        /* Loader */
        .typing-indicator {
            display: none;
            padding: 12px 16px;
            background: var(--surface);
            border-radius: 20px;
            border-bottom-left-radius: 4px;
            width: fit-content;
        }
        .typing-indicator span {
            display: inline-block;
            width: 6px; height: 6px;
            background: var(--text-muted);
            border-radius: 50%;
            animation: typing 1.4s infinite ease-in-out both;
            margin-right: 4px;
        }
        .typing-indicator span:nth-child(1) { animation-delay: -0.32s; }
        .typing-indicator span:nth-child(2) { animation-delay: -0.16s; }
        .typing-indicator span:nth-child(3) { margin-right: 0; }
        
        @keyframes typing {
            0%, 80%, 100% { transform: scale(0); opacity: 0.5; }
            40% { transform: scale(1); opacity: 1; }
        }
        
        /* Auth Overlay */
        #auth-overlay {
            position: fixed; top: 0; left: 0; width: 100%; height: 100%;
            background: var(--bg); z-index: 9999;
            display: flex; flex-direction: column; justify-content: center; align-items: center;
        }
    
        @media (prefers-color-scheme: light) {
            :root {
                --bg: #F2F2F7;
                --surface: #FFFFFF;
                --surface-hover: #E5E5EA;
                --text-main: #000000;
                --text-muted: #8E8E93;
                --border: rgba(0, 0, 0, 0.1);
            }
            .header, .bottom-bar {
                background: rgba(255, 255, 255, 0.7);
            }
            .modal-content {
                background: rgba(242, 242, 247, 0.95);
            }
            .bubble-ai {
                background-color: #E9E9EB;
                color: #000000;
            }
            #command {
            flex: 1;
            min-width: 0;
            width: 100%;
            background: var(--surface);
            border: 1px solid var(--border);
            color: var(--text-main);
            padding: 12px 16px;
            border-radius: 24px;
            font-size: 16px;
            outline: none;
            transition: border 0.2s;
            resize: none;
            overflow-y: hidden;
            line-height: 20px;
            min-height: 44px;
            max-height: 120px;
            box-sizing: border-box;
        }
            .icon-btn {
                background: rgba(0,0,0,0.05);
            }
            .slider {
                background-color: rgba(0,0,0,0.1);
            }
            .typing-indicator {
                background: #E9E9EB;
            }
        }

    </style>
</head>
<body>

    <!-- Auth -->
    <div id="auth-overlay">
        <h1 style="color:var(--accent); font-size:36px; font-weight:700; letter-spacing:-1px; margin-bottom:10px;">JARVIS</h1>
        <p style="color:var(--text-muted); margin-bottom:30px;">Enter Admin PIN to connect</p>
        <input type="password" id="pin-input" placeholder="PIN" style="padding:16px; font-size:24px; text-align:center; border-radius:16px; border:1px solid var(--border); background:var(--surface); color:white; margin-bottom:20px; width:200px; outline:none;">
        <button onclick="checkPin()" style="padding:14px 40px; font-size:16px; font-weight:600; border-radius:24px; background:var(--accent); color:white; border:none; cursor:pointer;">Unlock</button>
        <p id="auth-error" style="color:var(--danger); display:none; margin-top:15px; font-size:14px;">Incorrect PIN</p>
    </div>

    <!-- Header -->
    <div class="header">
            <button class="icon-btn" onclick="document.getElementById('settings-modal').style.display='flex'">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1Z"/></svg>
            </button>
            <div class="header-title">Jarvis AI</div>
            <button class="icon-btn danger" onclick="stopAudio()" style="background: rgba(255,59,48,0.1); color: #ff3b30;">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="4" width="16" height="16" rx="2" ry="2"/></svg>
            </button>
        </div>
    </div>

    <!-- Chat -->
    <div id="chat-container">
        <div class="message-row msg-ai">
            <div class="bubble bubble-ai">Systems online. Ready for your commands.</div>
        </div>
        <div class="message-row msg-ai typing-indicator" id="typing">
            <span></span><span></span><span></span>
        </div>
    </div>

    <!-- Bottom Bar -->
    <div class="bottom-bar">
        <div id="image-preview-widget">
            <img id="preview-img" src="" alt="Preview">
            <button id="clear-img-btn" onclick="clearImage()">X</button>
        </div>
        
        <form onsubmit="sendCommand(event)" class="controls-row">
            <input type="file" id="media-upload" accept="image/*" style="display: none;" onchange="showPreview()">
            
            <button type="button" class="icon-btn" onclick="document.getElementById('media-upload').click()">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/></svg>
            </button>
            
            <textarea id="command" placeholder="Message Jarvis..." rows="1"></textarea>
            
            <button type="button" id="mic-btn" class="icon-btn">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="22"/></svg>
            </button>
            
            <button type="submit" class="icon-btn primary">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>
            </button>
            
            
        </form>
    </div>

    <!-- Settings Modal -->
    <div id="settings-modal" class="modal-overlay">
        <div class="modal-content">
            <div class="modal-header">
                <div class="modal-title">Settings</div>
                <button class="modal-close" onclick="document.getElementById('settings-modal').style.display='none'">Done</button>
            </div>
            
            <div class="setting-row">
                <span class="setting-label">PC Speaker (Dual-Broadcast)</span>
                <label class="toggle-switch">
                    <input type="checkbox" id="toggle-laptop-speaker">
                    <span class="slider"></span>
                </label>
            </div>
            
            <div class="setting-row">
                <span class="setting-label">Phone Speaker (Voice Replies)</span>
                <label class="toggle-switch">
                    <input type="checkbox" id="toggle-phone-speaker">
                    <span class="slider"></span>
                </label>
            </div>
            
            <div class="setting-row">
                <span class="setting-label">Haptic Feedback (Vibration)</span>
                <label class="toggle-switch">
                    <input type="checkbox" id="toggle-haptics">
                    <span class="slider"></span>
                </label>
            </div>
            
            <div class="setting-row">
                <span class="setting-label danger">Safe Mode (Read-Only)</span>
                <label class="toggle-switch">
                    <input type="checkbox" id="toggle-safe-mode">
                    <span class="slider"></span>
                </label>
            </div>
            
            <p style="font-size:13px; color:var(--text-muted); margin-top:20px; line-height:1.4;">
                Blocks Jarvis from executing terminal commands, creating files, or running sandboxed code.
            </p>
        </div>
    </div>

    <script>

        let wakeLock = null;
        async function requestWakeLock() {
            try {
                if ('wakeLock' in navigator) {
                    wakeLock = await navigator.wakeLock.request('screen');
                    wakeLock.addEventListener('release', () => {
                        console.log('Screen Wake Lock released');
                    });
                    console.log('Screen Wake Lock acquired');
                }
            } catch (err) {
                console.error('WakeLock Error:', err.name, err.message);
            }
        }
        document.addEventListener('click', requestWakeLock, { once: true });

        let currentPin = localStorage.getItem('jarvis_pin');
        if (currentPin) {
            document.getElementById('auth-overlay').style.display = 'none';
        }

        function checkPin() {
            const pin = document.getElementById('pin-input').value;
            if (pin) {
                currentPin = pin;
                localStorage.setItem('jarvis_pin', pin);
                document.getElementById('auth-overlay').style.display = 'none';
            }
        }
        
        const chatContainer = document.getElementById('chat-container');
        const typingIndicator = document.getElementById('typing');
        const fileInput = document.getElementById('media-upload');
        const previewWidget = document.getElementById('image-preview-widget');
        const previewImg = document.getElementById('preview-img');

        function appendMessage(role, text) {
            const row = document.createElement('div');
            row.className = 'message-row msg-' + role;
            
            const bubble = document.createElement('div');
            bubble.className = 'bubble bubble-' + role;
            
            if (role === 'ai') {
                try {
                    bubble.innerHTML = marked.parse(text);
                } catch(e) {
                    bubble.textContent = text;
                }
            } else {
                bubble.textContent = text;
            }
            
            const wrapper = document.createElement('div');
            wrapper.style.display = 'flex';
            wrapper.style.flexDirection = 'column';
            wrapper.style.maxWidth = '85%';
            wrapper.appendChild(bubble);
            
            const timeDiv = document.createElement('div');
            timeDiv.className = 'timestamp timestamp-' + role;
            timeDiv.textContent = new Date().toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});
            wrapper.appendChild(timeDiv);
            
            row.appendChild(wrapper);
            chatContainer.insertBefore(row, typingIndicator);
            chatContainer.scrollTop = chatContainer.scrollHeight;
            return bubble;
        }

        function showPreview() {
            if (fileInput.files && fileInput.files[0]) {
                const reader = new FileReader();
                reader.onload = function(e) {
                    previewImg.src = e.target.result;
                    previewWidget.style.display = 'block';
                }
                reader.readAsDataURL(fileInput.files[0]);
            }
        }

        function clearImage() {
            fileInput.value = '';
            previewWidget.style.display = 'none';
        }

        async function sendCommand(e) {
            if (e) e.preventDefault();
            const inputField = document.getElementById('command');
            const cmd = inputField.value;
            
            if(!cmd.trim() && fileInput.files.length === 0) return;
            
            let userDisplay = cmd;
            if(fileInput.files.length > 0) userDisplay += ' [Image Attached]';
            appendMessage('user', userDisplay);
            
            inputField.value = '';
            inputField.style.height = '44px';
            typingIndicator.style.display = 'flex';
            chatContainer.scrollTop = chatContainer.scrollHeight;
            
            const formData = new FormData();
            formData.append('command', cmd || "What is in this image?");
            if(fileInput.files.length > 0) {
                formData.append('image', fileInput.files[0]);
                clearImage();
            }
            
            formData.append('pin', currentPin);
            formData.append('laptop_speaker', document.getElementById('toggle-laptop-speaker').checked);
            formData.append('safe_mode', document.getElementById('toggle-safe-mode').checked);
            
            try {
                const response = await fetch('/command_stream', { method: 'POST', body: formData });
                
                const contentType = response.headers.get("content-type");
                if (contentType && contentType.indexOf("application/json") !== -1) {
                    const result = await response.json();
                    typingIndicator.style.display = 'none';
                    if (result.response && result.response.includes('Unauthorized')) {
                        document.getElementById('auth-error').style.display = 'block';
                        document.getElementById('auth-overlay').style.display = 'flex';
                        localStorage.removeItem('jarvis_pin');
                    } else {
                        if (document.getElementById('toggle-haptics').checked && 'vibrate' in navigator) navigator.vibrate([200, 100, 200]);
                        appendMessage('ai', result.response);
                    }
                    return;
                }
                
                typingIndicator.style.display = 'none';
                const reader = response.body.getReader();
                const decoder = new TextDecoder("utf-8");
                let done = false;
                
                const row = document.createElement('div');
                row.className = 'message-row msg-ai';
                const msgDiv = document.createElement('div');
                msgDiv.className = 'bubble bubble-ai';
                
                const wrapper = document.createElement('div');
                wrapper.style.display = 'flex';
                wrapper.style.flexDirection = 'column';
                wrapper.style.maxWidth = '85%';
                wrapper.appendChild(msgDiv);
                
                const timeDiv = document.createElement('div');
                timeDiv.className = 'timestamp timestamp-ai';
                timeDiv.textContent = new Date().toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});
                wrapper.appendChild(timeDiv);
                
                row.appendChild(wrapper);
                chatContainer.insertBefore(row, typingIndicator);
                
                let fullText = "";
                
                while (!done) {
                    const { value, done: readerDone } = await reader.read();
                    done = readerDone;
                    
                    if (done && document.getElementById('toggle-haptics').checked && 'vibrate' in navigator) navigator.vibrate([200, 100, 200]);
                    
                    if (value) {
                        fullText += decoder.decode(value, {stream: true});
                        
                        let match = fullText.match(/\\[PLAY_AUDIO:(.*?)\\]/);
                        if (match) {
                            let audioUrl = match[1];
                            fullText = fullText.replace(match[0], '');
                            if (document.getElementById('toggle-phone-speaker').checked) {
                                new Audio(audioUrl).play();
                            }
                        }
                        
                        try {
                            msgDiv.innerHTML = marked.parse(fullText);
                        } catch (e) {
                            msgDiv.textContent = fullText;
                        }
                        chatContainer.scrollTop = chatContainer.scrollHeight;
                    }
                }
            } catch (err) {
                typingIndicator.style.display = 'none';
                console.error(err);
                appendMessage('ai', "**Error:** Could not connect to PC server.");
            }
        }
        
        function stopAudio() {
            const fd = new FormData(); 
            fd.append('pin', currentPin); 
            fetch('/stop_audio', {method:'POST', body: fd});
            if (document.getElementById('toggle-haptics').checked && 'vibrate' in navigator) navigator.vibrate(100);
        }
        
        
        const micBtn = document.getElementById('mic-btn');
        const inputField = document.getElementById('command');
        
        // Auto-expanding textarea logic
        inputField.addEventListener('input', function() {
            this.style.height = '44px';
            if (this.value !== '') {
                this.style.height = Math.min(this.scrollHeight, 120) + 'px';
            }
        });
        
        // Submit on Enter (unless Shift+Enter)
        inputField.addEventListener('keydown', function(e) {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                document.querySelector('.icon-btn.primary').click();
            }
        });

        
        if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
            const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
            const recognition = new SpeechRecognition();
            recognition.continuous = false;
            recognition.interimResults = false;
            recognition.lang = 'en-US';
            
            let isRecording = false;
            
            micBtn.onclick = function() {
                if (isRecording) {
                    recognition.stop();
                    return;
                }
                recognition.start();
                micBtn.classList.add('recording');
                isRecording = true;
                if (document.getElementById('toggle-haptics').checked && 'vibrate' in navigator) navigator.vibrate(50);
            };
            
            recognition.onresult = function(event) {
                inputField.value = event.results[0][0].transcript;
                sendCommand();
            };
            
            recognition.onend = function() {
                micBtn.classList.remove('recording');
                isRecording = false;
            };
            
            recognition.onerror = function(event) {
                console.error('Speech error', event);
                micBtn.classList.remove('recording');
                isRecording = false;
            };
        } else {
            micBtn.style.display = 'none';
        }
    </script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
async def get_ui():
    return HTML_CONTENT


@app.post("/command_stream")
async def execute_command_stream(command: str = Form(...), image: Optional[UploadFile] = File(None), pin: str = Form(None), laptop_speaker: str = Form("true"), safe_mode: str = Form("false")):
    if pin is None or pin.strip() != CORRECT_PIN.strip():
        return {"response": "**Error:** Unauthorized. Incorrect PIN."}
        
    image_bytes = None
    if image:
        image_bytes = await image.read()
        
    async def generator():
        orchestrator.play_on_laptop = (laptop_speaker == "true")
        orchestrator.safe_mode = (safe_mode == "true")
        for chunk in orchestrator.process_command_stream(command, image_bytes):
            yield chunk
            
    return StreamingResponse(generator(), media_type="text/plain")

@app.post("/command")
async def execute_command(command: str = Form(...), image: Optional[UploadFile] = File(None), pin: str = Form(None)):
    if pin is None or pin.strip() != CORRECT_PIN.strip():
        return {"response": "**Error:** Unauthorized. Incorrect PIN."}
        
    image_bytes = None
    if image:
        image_bytes = await image.read()
    response = orchestrator.process_command(command, image_bytes)
    return {"response": response}

@app.post("/stop_audio")
def stop_audio(pin: str = Form(None)):
    if pin is None or pin.strip() != CORRECT_PIN.strip():
        return {"status": "unauthorized"}
    import pygame
    if pygame.mixer.get_init():
        pygame.mixer.music.stop()
    return {"status": "stopped"}
