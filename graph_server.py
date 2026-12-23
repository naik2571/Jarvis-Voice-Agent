import warnings
warnings.filterwarnings('ignore', category=UserWarning)
warnings.filterwarnings('ignore', category=DeprecationWarning)
from fastapi import FastAPI, Form, File, UploadFile, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from typing import Optional
from graph_orchestrator import jarvis_graph, local_engine as _shared_local, cloud_engine as _shared_cloud
import os
import sys
import hmac
import secrets
import hashlib
from collections import defaultdict
import time as _time_module
from dotenv import load_dotenv

# INITIALIZE ORCHESTRATOR GLOBALLY ONCE — reusing graph_orchestrator singletons & lazy-loading Piper TTS
from orchestrator import HybridOrchestrator
orchestrator = HybridOrchestrator(local_engine=_shared_local, cloud_engine=_shared_cloud, lazy_voice=True)
from logger_service import log_command, log_response, log_security, get_recent_logs, LOG_FILE
from execution_bridge import get_bridge
import asyncio as _asyncio

_bridge = get_bridge()
_server_serial_lock = _asyncio.Lock()

# --- Per-IP rate limiter (no external dependency) ---
_request_log: dict = defaultdict(list)

def _is_rate_limited(ip: str, max_req: int = 15, window: int = 60) -> bool:
    now = _time_module.time()
    # Periodic prune runs even for brand-new IPs so one-shot scanners cannot grow _request_log unboundedly
    if len(_request_log) > 256:
        stale_ips = [k for k, v in _request_log.items() if not v or now - v[-1] >= window]
        for k in stale_ips:
            _request_log.pop(k, None)
    recent = [t for t in _request_log.get(ip, []) if now - t < window]
    if len(recent) >= max_req:
        _request_log[ip] = recent
        return True
    recent.append(now)
    _request_log[ip] = recent
    return False

# --- One-time approval token store (CRIT-03) ---
# Stores the active HITL session so /approve_action can re-attach to the correct thread.
_pending_approval: dict = {"token": None, "thread_id": None}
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
                
                const reader = response.body.getReader();
                const decoder = new TextDecoder("utf-8");
                let done = false;
                let fullText = "";
                let rowCreated = false;
                let row = null;
                let msgDiv = null;
                
                while (!done) {
                    const { value, done: readerDone } = await reader.read();
                    done = readerDone;
                    
                    if (done && document.getElementById('toggle-haptics').checked && 'vibrate' in navigator) navigator.vibrate([200, 100, 200]);
                    
                    if (value) {
                        fullText += decoder.decode(value, {stream: true});
                        
                        // Parse audio tags safely
                        let audioTagStart = fullText.indexOf('[PLAY_AUDIO:');
                        if (audioTagStart !== -1) {
                            let audioTagEnd = fullText.indexOf(']', audioTagStart);
                            if (audioTagEnd !== -1) {
                                let audioUrl = fullText.substring(audioTagStart + 12, audioTagEnd);
                                fullText = fullText.substring(0, audioTagStart) + fullText.substring(audioTagEnd + 1);
                                if (document.getElementById('toggle-phone-speaker').checked) {
                                    new Audio(audioUrl).play();
                                }
                            }
                        }
                        
                        // Check if we have visible text or interactive approval payload
                        let displayTest = fullText.replace(/__JSON_PAYLOAD_START__[\\s\\S]*?__JSON_PAYLOAD_END__/, '').trim();
                        let hasApproval = fullText.indexOf('__JSON_PAYLOAD_START__') !== -1;
                        
                        if (!rowCreated && (displayTest.length > 0 || hasApproval)) {
                            typingIndicator.style.display = 'none';
                            row = document.createElement('div');
                            row.className = 'message-row msg-ai';
                            msgDiv = document.createElement('div');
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
                            rowCreated = true;
                        }
                        
                        // Extract JSON approval payload if graph is paused
                        let jsonStart = fullText.indexOf('__JSON_PAYLOAD_START__');
                        let jsonEnd = fullText.indexOf('__JSON_PAYLOAD_END__');
                        if (jsonStart !== -1 && jsonEnd !== -1) {
                            let payloadStr = fullText.substring(jsonStart + 22, jsonEnd).trim();
                            fullText = fullText.substring(0, jsonStart) + fullText.substring(jsonEnd + 20);
                            try {
                                let payload = JSON.parse(payloadStr);
                                if (payload.type === 'interactive_approval') {
                                    const btnContainer = document.createElement('div');
                                    btnContainer.style.marginTop = '15px';
                                    btnContainer.style.display = 'flex';
                                    btnContainer.style.gap = '10px';
                                    
                                    const warningTxt = document.createElement('div');
                                    warningTxt.style.color = 'var(--danger)';
                                    warningTxt.style.fontSize = '12px';
                                    warningTxt.style.marginBottom = '8px';
                                    warningTxt.innerHTML = '⚠️ <b>DANGEROUS ACTION DETECTED</b><br>Target: <code>' + payload.target + '</code>';
                                    
                                    const approveBtn = document.createElement('button');
                                    approveBtn.textContent = 'Approve Action';
                                    approveBtn.style.background = '#34C759'; // iOS Green
                                    approveBtn.style.color = 'white';
                                    approveBtn.style.border = 'none';
                                    approveBtn.style.padding = '8px 16px';
                                    approveBtn.style.borderRadius = '8px';
                                    approveBtn.style.fontWeight = 'bold';
                                    
                                    const denyBtn = document.createElement('button');
                                    denyBtn.textContent = 'Deny';
                                    denyBtn.style.background = 'var(--surface-hover)';
                                    denyBtn.style.color = 'white';
                                    denyBtn.style.border = 'none';
                                    denyBtn.style.padding = '8px 16px';
                                    denyBtn.style.borderRadius = '8px';
                                    
                                    approveBtn.onclick = async function() {
                                        approveBtn.disabled = true;
                                        denyBtn.disabled = true;
                                        approveBtn.textContent = 'Executing...';
                                        const fd = new FormData();
                                        fd.append('pin', currentPin);
                                        fd.append('approval_token', payload.approval_token || '');
                                        const resp = await fetch('/approve_action', {method: 'POST', body: fd});
                                        const resJson = await resp.json();
                                        btnContainer.remove();
                                        appendMessage('ai', resJson.response);
                                    };
                                    
                                    denyBtn.onclick = function() {
                                        btnContainer.remove();
                                        appendMessage('ai', 'Action cancelled by user.');
                                    };
                                    
                                    btnContainer.appendChild(approveBtn);
                                    btnContainer.appendChild(denyBtn);
                                    
                                    if (msgDiv) {
                                        msgDiv.appendChild(warningTxt);
                                        msgDiv.appendChild(btnContainer);
                                    }
                                }
                            } catch(e) { console.error("Failed to parse interactive JSON", e); }
                        }
                        
                        if (msgDiv) {
                            try {
                                if (!msgDiv.querySelector('button')) {
                                    msgDiv.innerHTML = marked.parse(fullText);
                                }
                            } catch (e) {
                                if (!msgDiv.querySelector('button')) {
                                    msgDiv.textContent = fullText;
                                }
                            }
                            chatContainer.scrollTop = chatContainer.scrollHeight;
                        }
                    }
                }
                
                typingIndicator.style.display = 'none';
                if (!rowCreated) {
                    appendMessage('ai', fullText.trim() ? fullText : "**Error:** No response received from Jarvis.");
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

        
        const recognitionLang = "__JARVIS_SPEECH_LANG__";
        if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
            const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
            const recognition = new SpeechRecognition();
            recognition.continuous = false;
            recognition.interimResults = false;
            recognition.lang = recognitionLang;
            
            let isRecording = false;
            const defaultPlaceholder = inputField.placeholder;
            
            micBtn.onclick = function() {
                if (isRecording) {
                    recognition.stop();
                    return;
                }
                try {
                    recognition.start();
                } catch (err) {
                    console.warn('Speech start skipped:', err);
                }
            };

            recognition.onstart = function() {
                micBtn.classList.add('recording');
                isRecording = true;
                inputField.placeholder = `Listening (${recognitionLang})...`;
                if (document.getElementById('toggle-haptics').checked && 'vibrate' in navigator) navigator.vibrate(50);
            };
            
            recognition.onresult = function(event) {
                inputField.value = event.results[0][0].transcript;
                inputField.placeholder = defaultPlaceholder;
                sendCommand();
            };
            
            recognition.onend = function() {
                micBtn.classList.remove('recording');
                isRecording = false;
                inputField.placeholder = defaultPlaceholder;
            };
            
            recognition.onerror = function(event) {
                console.error('Speech error', event);
                micBtn.classList.remove('recording');
                isRecording = false;
                const code = (event && event.error) || 'unknown';
                const msgs = {
                    'not-allowed': 'Mic permission blocked — allow microphone access.',
                    'no-speech': 'No speech detected — tap mic and try again.',
                    'audio-capture': 'No microphone found on this device.',
                    'network': 'Speech service network error.'
                };
                inputField.placeholder = msgs[code] || `Mic error: ${code}`;
                setTimeout(() => { if (!isRecording) inputField.placeholder = defaultPlaceholder; }, 3500);
            };
        } else {
            micBtn.style.display = 'none';
        }
    </script>
</body>
</html>
"""

def _resolve_speech_lang() -> str:
    """Map JARVIS_SPEECH_LANG / JARVIS_LANG_CODE env vars to a BCP-47 SpeechRecognition tag."""
    explicit = (os.getenv("JARVIS_SPEECH_LANG") or "").strip()
    if explicit:
        return explicit
    code = (os.getenv("JARVIS_LANG_CODE") or "").strip().upper()
    mapping = {
        "EN": "en-IN",
        "HI": "hi-IN",
        "ES": "es-ES",
        "FR": "fr-FR",
        "DE": "de-DE",
        "JA": "ja-JP",
        "ZH": "zh-CN",
        "AR": "ar-SA",
        "PT": "pt-BR",
        "RU": "ru-RU",
    }
    return mapping.get(code, "en-IN")


@app.get("/", response_class=HTMLResponse)
async def get_ui():
    return HTML_CONTENT.replace("__JARVIS_SPEECH_LANG__", _resolve_speech_lang())


@app.post("/command_stream")
async def execute_command_stream(request: Request, command: str = Form(...), image: Optional[UploadFile] = File(None), pin: str = Form(None), laptop_speaker: str = Form("true"), safe_mode: str = Form("false")):
    # --- CRIT-02: Rate limiting + constant-time PIN comparison ---
    client_ip = request.client.host if request.client else "unknown"
    if _is_rate_limited(client_ip):
        return {"response": "**Error:** Too many requests. Please wait before retrying."}
    if not hmac.compare_digest((pin or "").strip(), CORRECT_PIN.strip()):
        return {"response": "**Error:** Unauthorized. Incorrect PIN."}

    # --- PERF-03: Per-session thread_id derived from PIN hash (same user = consistent history) ---
    thread_id = "user_" + hashlib.sha256((pin or "").encode()).hexdigest()[:16]
    session_config = {"configurable": {"thread_id": thread_id}}

    image_path = None
    if image:
        image_path = os.path.join(media_dir, f"upload_{int(_time_module.time())}.png")
        with open(image_path, "wb") as f:
            f.write(await image.read())

    log_command(command, client_ip=client_ip, has_image=bool(image_path))

    async def generator():
        import json
        async with _server_serial_lock:
            with _bridge.exclusive_context(name=f"stream:{command[:40]}"):
                orchestrator.play_on_laptop = (laptop_speaker == "true")

                # 1. Provide input to the graph
                inputs = {
                    "command": command,
                    "user_image_path": image_path,
                    "safe_mode": (safe_mode == "true")
                }

                # 2. Stream events from LangGraph
                try:
                    from graph_orchestrator import jarvis_graph
                    async for event in jarvis_graph.astream_events(inputs, session_config, version="v2"):
                        kind = event["event"]
                        if kind == "on_chat_model_stream":
                            yield event["data"]["chunk"].content
                        elif kind == "on_chain_end":
                            node_name = event.get("name", "")
                            if node_name in ["native_executor", "local_agent", "cloud_agent"]:
                                output = event.get("data", {}).get("output", {})
                                if isinstance(output, dict) and "final_response" in output:
                                    final_text = output["final_response"]
                                    log_response(command, final_text)
                                    yield final_text
                                    tts_tag = await _asyncio.to_thread(orchestrator.speak, final_text, return_tag=True)
                                    if tts_tag:
                                        yield "\n" + tts_tag
                except Exception as err:
                    err_msg = f"I encountered an error executing that command: {err}"
                    log_response(command, err_msg)
                    yield err_msg

                # 3. Check if graph paused for HITL approval (local or cloud path)
                state = jarvis_graph.get_state(session_config)
                next_nodes = state.next or []

                paused_on_local = "requires_approval_node" in next_nodes
                paused_on_cloud = "cloud_requires_approval_node" in next_nodes

                if paused_on_local or paused_on_cloud:
                    # --- CRIT-03: Generate one-time token bound to this session ---
                    approval_token = secrets.token_urlsafe(32)
                    _pending_approval["token"] = approval_token
                    _pending_approval["thread_id"] = thread_id
                    _pending_approval["path"] = "cloud" if paused_on_cloud else "local"  # NEW-04

                    action = state.values.get("intent_action") or state.values.get("command", "")
                    target = state.values.get("intent_target", "")
                    path   = "cloud" if paused_on_cloud else "local"

                    payload = json.dumps({
                        "type": "interactive_approval",
                        "path": path,
                        "action": action,
                        "target": target,
                        "approval_token": approval_token
                    })
                    yield f"__JSON_PAYLOAD_START__\n{payload}\n__JSON_PAYLOAD_END__"

    return StreamingResponse(generator(), media_type="text/plain")

@app.post("/command")
async def execute_command(command: str = Form(...), image: Optional[UploadFile] = File(None), pin: str = Form(None)):
    if not hmac.compare_digest((pin or "").strip(), CORRECT_PIN.strip()):
        return {"response": "**Error:** Unauthorized. Incorrect PIN."}

    image_path = None
    if image:
        image_path = os.path.join(media_dir, f"upload_{int(_time_module.time())}.png")
        with open(image_path, "wb") as f:
            f.write(await image.read())
    async with _server_serial_lock:
        response = await _asyncio.to_thread(
            _bridge.run,
            orchestrator.process_command,
            command,
            image_path,
            name=f"cmd:{command[:40]}",
        )
    return {"response": response}


@app.post("/approve_action")
async def approve_action(pin: str = Form(None), approval_token: str = Form(None)):
    # --- CRIT-02: constant-time PIN check ---
    if not hmac.compare_digest((pin or "").strip(), CORRECT_PIN.strip()):
        return {"response": "Unauthorized"}

    # --- CRIT-03: validate one-time CSRF approval token ---
    stored_token = _pending_approval.get("token") or ""
    if not stored_token or not hmac.compare_digest((approval_token or ""), stored_token):
        return {"response": "Invalid or expired approval token. Please re-issue the command."}

    # Consume token immediately (one-time use)
    thread_id  = _pending_approval["thread_id"]
    hitl_path  = _pending_approval.get("path", "local")  # NEW-04: which gate fired
    _pending_approval["token"]     = None
    _pending_approval["thread_id"] = None
    _pending_approval["path"]      = None

    # Re-attach to the correct per-session LangGraph thread
    session_config = {"configurable": {"thread_id": thread_id}}

    # NEW-04: reset the correct HITL flag based on which gate was triggered and grant one-time approval
    if hitl_path == "cloud":
        update_dict = {"cloud_requires_approval": False, "dangerous_approved": True}
    else:
        update_dict = {"requires_approval": False, "dangerous_approved": True}

    from graph_orchestrator import jarvis_graph
    jarvis_graph.update_state(session_config, update_dict)
    log_security("HITL_APPROVED", f"Action approved by user for thread {thread_id} ({hitl_path} path)")

    # Resume execution from the checkpoint
    responses = []
    async for event in jarvis_graph.astream_events(None, session_config, version="v2"):
        if event["event"] == "on_chain_end" and event.get("name") in ["native_executor", "local_agent", "cloud_agent"]:
            responses.append(event["data"]["output"].get("final_response", ""))

    return {"response": "".join(responses)}

@app.post("/stop_audio")
async def stop_audio(pin: str = Form(None)):
    # --- CRIT-02: constant-time PIN; async def unblocks event loop (PERF-01) ---
    if not hmac.compare_digest((pin or "").strip(), CORRECT_PIN.strip()):
        return {"status": "unauthorized"}
    import asyncio
    import pygame
    def _stop():
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
    await asyncio.to_thread(_stop)
    return {"status": "stopped"}

@app.get("/bridge")
async def bridge_status(pin: str = None):
    """Retrieve live ExecutionBridge queue and active task status."""
    if pin and not hmac.compare_digest(pin.strip(), CORRECT_PIN.strip()):
        return {"error": "Unauthorized. Incorrect PIN."}
    return {"status": "ok", "bridge": _bridge.status()}

@app.get("/logs")
async def view_activity_logs(lines: int = 50, pin: str = None):
    """Retrieve the latest entries from jarvis_activity.log."""
    if pin and not hmac.compare_digest(pin.strip(), CORRECT_PIN.strip()):
        return {"error": "Unauthorized. Incorrect PIN."}
    return {
        "status": "ok",
        "log_file": LOG_FILE,
        "count": min(lines, 500),
        "logs": get_recent_logs(max_lines=lines)
    }


def _env_file_path() -> str:
    if getattr(sys, "frozen", False):
        return os.path.join(os.path.dirname(sys.executable), ".env")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")


@app.get("/settings/keys")
async def get_env_keys(request: Request):
    """List configured .env key names with masked values (X-PIN header + rate-limited)."""
    client_ip = request.client.host if request.client else "unknown"
    if _is_rate_limited(client_ip):
        return {"error": "Too many requests. Please wait before retrying."}
    pin = request.headers.get("X-PIN", "")
    if not hmac.compare_digest(pin.strip(), CORRECT_PIN.strip()):
        return {"error": "Unauthorized. Incorrect PIN."}
    path = _env_file_path()
    masked = {}
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                k, v = s.split("=", 1)
                k = k.strip()
                v = v.strip()
                masked[k] = ("***" + v[-4:]) if len(v) > 4 else ("***" if v else "")
    return {"status": "ok", "keys": masked}


@app.post("/settings/keys")
async def set_env_key(request: Request, key: str = Form(...), value: str = Form(...)):
    """Add or update an API key or setting in .env (X-PIN header + rate-limited)."""
    client_ip = request.client.host if request.client else "unknown"
    if _is_rate_limited(client_ip):
        return {"error": "Too many requests. Please wait before retrying."}
    pin = request.headers.get("X-PIN", "")
    if not hmac.compare_digest(pin.strip(), CORRECT_PIN.strip()):
        return {"error": "Unauthorized. Incorrect PIN."}
    clean_key = key.strip().upper().replace(" ", "_")
    if not clean_key or not clean_key.replace("_", "").isalnum():
        return {"error": "Invalid key name. Use letters, numbers, and underscores only."}
    clean_val = value.strip()
    path = _env_file_path()
    lines = []
    updated = False
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if line.strip().startswith(f"{clean_key}="):
                    lines.append(f"{clean_key}={clean_val}\n")
                    updated = True
                else:
                    lines.append(line if line.endswith("\n") else line + "\n")
    if not updated:
        lines.append(f"{clean_key}={clean_val}\n")
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(lines)
    os.environ[clean_key] = clean_val
    return {"status": "ok", "key": clean_key, "updated": updated}
