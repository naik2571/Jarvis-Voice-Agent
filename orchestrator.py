import os
import subprocess
import sys
from local_engine import LocalEngine
from cloud_engine import CloudEngine
from system_tools import find_file

class HybridOrchestrator:
    def __init__(self, local_engine=None, cloud_engine=None, lazy_voice: bool = True):
        # Reuse singleton engines when injected (avoids double registry scans & duplicate threads)
        self.local = local_engine if local_engine is not None else LocalEngine()
        self.cloud = cloud_engine if cloud_engine is not None else CloudEngine()

        self._voice_loaded = False
        self._sec_voice_loaded = False
        self.voice = None
        self.sample_rate = None
        self.sec_lang_code = os.environ.get("JARVIS_LANG_CODE")
        self.sec_voice_online = os.environ.get("JARVIS_VOICE_ONLINE")
        self.sec_voice_offline = None
        self.sec_sample_rate = None

        if not lazy_voice:
            self._ensure_voice_loaded(is_secondary=False)
            if self.sec_lang_code:
                self._ensure_voice_loaded(is_secondary=True)

    def _ensure_voice_loaded(self, is_secondary: bool = False):
        """Lazy-load Piper ONNX voice models only when offline TTS fallback is actually needed."""
        if is_secondary:
            if self._sec_voice_loaded or not self.sec_lang_code:
                return
            self._sec_voice_loaded = True
            print(f"Loading {self.sec_lang_code} Voice Model (Piper TTS)...")
            sec_model_path = os.path.join(os.path.dirname(__file__), "piper_voices", f"{self.sec_lang_code}.onnx")
            try:
                from piper.voice import PiperVoice
                self.sec_voice_offline = PiperVoice.load(sec_model_path)
                self.sec_sample_rate = self.sec_voice_offline.config.sample_rate
            except Exception as e:
                print(f"Failed to load secondary Piper voice: {e}")
        else:
            if self._voice_loaded:
                return
            self._voice_loaded = True
            print("Loading English Voice Model (Piper TTS)...")
            voice_model_path = os.path.join(os.path.dirname(__file__), "piper_voices", "voice.onnx")
            try:
                from piper.voice import PiperVoice
                self.voice = PiperVoice.load(voice_model_path)
                self.sample_rate = self.voice.config.sample_rate
            except Exception as e:
                print(f"Failed to load English Piper voice: {e}")
                self.voice = None

    def speak(self, text: str, return_tag=False):
        is_secondary = False
        
        if self.sec_lang_code and text.startswith(f"[{self.sec_lang_code}]"):
            is_secondary = True
            text = text[len(self.sec_lang_code)+2:].strip()
        elif text.startswith("[HI]"): # fallback legacy support
            is_secondary = True
            text = text[4:].strip()
        elif text.startswith("[EN]"):
            text = text[4:].strip()
            
        import re as _re
        tts_text = _re.sub(r"[*_#`~>]+", "", text)
        tts_text = _re.sub(r"-{3,}", " ", tts_text)
        tts_text = _re.sub(r"\s+", " ", tts_text).strip()
        if not tts_text:
            return ""
        
        if os.environ.get("JARVIS_VOICE_MODE") != "1":
            safe_print = f"JARVIS: {text}".encode('ascii', 'replace').decode('ascii')
            print(safe_print)
        
        import wave
        os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
        import pygame
        import time

        media_dir = os.path.join(os.path.dirname(__file__), "media")
        os.makedirs(media_dir, exist_ok=True)
        filename = f"tts_{int(time.time())}"
        audio_file = os.path.join(media_dir, filename + ".mp3")
        tts_engine = os.environ.get("JARVIS_TTS_ENGINE", "piper").strip().lower()

        def _synth_edge() -> bool:
            if is_secondary and getattr(self, 'sec_voice_online', None):
                voice_name = self.sec_voice_online
            else:
                voice_name = "en-IN-PrabhatNeural"
            try:
                import asyncio
                import edge_tts
                tts_rate = os.environ.get("JARVIS_TTS_RATE", "+30%")  # 1.3x speed by default
                async def _synth():
                    await asyncio.wait_for(
                        edge_tts.Communicate(tts_text, voice_name, rate=tts_rate).save(audio_file),
                        timeout=10.0,
                    )
                asyncio.run(_synth())
                return True
            except Exception as e:
                print(f"Edge-TTS failed: {e}")
                return False

        is_online = False
        if tts_engine == "edge":
            if not _synth_edge():
                return ""
            is_online = True
        else:
            # Always try offline Piper first; fall back to Edge-TTS if unavailable or failing
            self._ensure_voice_loaded(is_secondary=is_secondary)
            active_voice = self.sec_voice_offline if is_secondary else self.voice
            active_sr = self.sec_sample_rate if is_secondary else self.sample_rate
            if active_voice is None:
                print("(Offline Voice module missing — falling back to Edge-TTS)")
                if not _synth_edge():
                    return ""
                is_online = True
            else:
                # Sentence-by-sentence streaming for instant first-word playback in CLI/voice mode
                if not return_tag and getattr(self, 'play_on_laptop', True):
                    import queue, threading
                    sentences = [s.strip() for s in _re.split(r"(?<=[.!?])\s+|\n+", tts_text) if s.strip()]
                    if len(sentences) > 1:
                        q: queue.Queue = queue.Queue(maxsize=2)
                        def _producer():
                            for idx, sent in enumerate(sentences):
                                p_file = os.path.join(media_dir, f"{filename}_s{idx}.wav")
                                try:
                                    with wave.open(p_file, 'w') as wf:
                                        wf.setnchannels(1)
                                        wf.setsampwidth(2)
                                        wf.setframerate(active_sr)
                                        for chunk in active_voice.synthesize(sent):
                                            wf.writeframes(chunk.audio_int16_bytes)
                                    q.put(p_file)
                                except Exception:
                                    pass
                            q.put(None)

                        threading.Thread(target=_producer, daemon=True).start()
                        try:
                            pygame.mixer.init()
                            while True:
                                p_file = q.get()
                                if p_file is None:
                                    break
                                pygame.mixer.music.load(p_file)
                                pygame.mixer.music.play()
                                while pygame.mixer.music.get_busy():
                                    pygame.time.Clock().tick(15)
                                try:
                                    os.remove(p_file)
                                except OSError:
                                    pass
                            pygame.mixer.quit()
                        except Exception as e:
                            print(f"Failed to play audio: {e}")
                        return ""

                try:
                    audio_file = os.path.join(media_dir, filename + ".wav")
                    with wave.open(audio_file, 'w') as f:
                        f.setnchannels(1)
                        f.setsampwidth(2)
                        f.setframerate(active_sr)
                        for chunk in active_voice.synthesize(tts_text):
                            f.writeframes(chunk.audio_int16_bytes)
                except Exception as e:
                    print(f"Offline Piper TTS failed: {e}. Falling back to Edge-TTS.")
                    audio_file = os.path.join(media_dir, filename + ".mp3")
                    if not _synth_edge():
                        return ""
                    is_online = True
            
        if getattr(self, 'play_on_laptop', True):
            try:
                pygame.mixer.init()
                pygame.mixer.music.load(audio_file)
                pygame.mixer.music.play()
                while pygame.mixer.music.get_busy():
                    pygame.time.Clock().tick(10)
                pygame.mixer.quit()
            except Exception as e:
                print(f"Failed to play audio: {e}")
                
        return f"[PLAY_AUDIO:/media/{os.path.basename(audio_file)}]"

    def smart_speak(self, text: str):
        import re
        sentences = re.split(r'[.!?]+', text)
        sentences = [s.strip() for s in sentences if s.strip()]
        if len(sentences) > 20:
            return self.speak("I have sent the full details to your screen, sir.")
        else:
            return self.speak(text)

    def process_command(self, command: str, user_image: bytes = None) -> str:
        cmd_lower = command.lower().strip()
        
        from commands_db import EXIT_COMMANDS, WEB_APPS, WIN_APPS, MACRO_CMDS


        if "scan" in cmd_lower and "pdf" in cmd_lower:
            def scan_gen():
                yield "[EN] Bypassing cloud API. Manually initializing offline PDF scanner...\n"
                import os
                import chromadb
                try:
                    import PyPDF2
                except ImportError:
                    yield "Please run: pip install PyPDF2"
                    return
                    
                desktop = os.path.join(os.environ.get("USERPROFILE"), "Desktop")
                client = chromadb.PersistentClient(path=os.path.join(os.environ.get("APPDATA"), "jarvis_memory"))
                collection = client.get_or_create_collection("desktop_pdfs")
                
                pdf_files = [f for f in os.listdir(desktop) if f.lower().endswith(".pdf")]
                if not pdf_files:
                    yield "No PDFs found on the Desktop."
                    return
                
                docs, metadatas, ids = [], [], []
                doc_id = 1
                for pdf_file in pdf_files:
                    pdf_path = os.path.join(desktop, pdf_file)
                    try:
                        with open(pdf_path, 'rb') as f:
                            reader = PyPDF2.PdfReader(f)
                            for page in reader.pages:
                                text = page.extract_text()
                                if text:
                                    docs.append(text)
                                    metadatas.append({"source": pdf_file})
                                    ids.append(f"doc_{doc_id}")
                                    doc_id += 1
                    except Exception as e:
                        print(f"Failed to read {pdf_path}: {e}")
                        
                if docs:
                    collection.add(documents=docs, metadatas=metadatas, ids=ids)
                    yield f"Successfully indexed {len(pdf_files)} PDFs into the offline brain!"
                else:
                    yield "PDFs found but no text could be extracted."
            return scan_gen()

        if user_image and ("copy" in cmd_lower or "paste" in cmd_lower or "clipboard" in cmd_lower):
            try:
                import win32clipboard
                from io import BytesIO
                from PIL import Image
                
                image = Image.open(BytesIO(user_image))
                output = BytesIO()
                image.convert("RGB").save(output, "BMP")
                data = output.getvalue()[14:]
                output.close()
                
                win32clipboard.OpenClipboard()
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
                win32clipboard.CloseClipboard()
                
                msg = "[EN] Image successfully transferred to your PC clipboard!"
                if "paste" in cmd_lower:
                    import pyautogui
                    pyautogui.hotkey('ctrl', 'v')
                    msg = "[EN] Image transferred and pasted into your active window!"
                
                self.speak(msg)
                return msg
            except Exception as e:
                return f"**Error:** Could not copy image to clipboard: {e}"

        
        # 0. HARDCODED SYSTEM EXIT
        if cmd_lower in EXIT_COMMANDS:
            self.speak("[EN] Shutting down the Smart Remote server. Goodbye sir.")
            import os
            os._exit(0)
            
        # 1. HIGH-SPEED DIRECT OS COMMANDS (Bypass all LLMs)
        is_open_cmd = False
        app_name = ""

        if cmd_lower.startswith("open ") or cmd_lower.startswith("launch "):
            is_open_cmd = True
            app_name = cmd_lower.replace("open ", "").replace("launch ", "").strip()
        elif " kholo" in cmd_lower:
            is_open_cmd = True
            app_name = cmd_lower.replace(" kholo", "").strip()
        elif " chalu karo" in cmd_lower:
            is_open_cmd = True
            app_name = cmd_lower.replace(" chalu karo", "").strip()
            
        if is_open_cmd and app_name:
            import re
            app_name = re.sub(r'[^a-zA-Z0-9 ]', '', app_name).strip()
            
            import difflib
            all_apps = list(WEB_APPS.keys()) + list(WIN_APPS.keys()) + list(MACRO_CMDS.keys())
            
            matches = difflib.get_close_matches(app_name, all_apps, n=1, cutoff=0.55)
            if matches:
                app_name = matches[0]

        if is_open_cmd and app_name:
            if ' in ' in app_name or ' with ' in app_name or '.' in app_name:
                is_open_cmd = False

        if is_open_cmd and app_name:
            import subprocess
            success = False
            if app_name in WEB_APPS:
                subprocess.Popen(f'start "" "{WEB_APPS[app_name]}"', shell=True)
                success = True
            elif app_name in WIN_APPS:
                subprocess.Popen(f'start "" "{WIN_APPS[app_name]}"', shell=True)
                success = True
            else:
                from system_tools import find_and_launch_app
                success = find_and_launch_app(app_name)
            
            if success:
                if "kholo" in cmd_lower or "chalu karo" in cmd_lower:
                    self.speak(f"[HI] ??? {app_name} ??? ??? ???")
                else:
                    self.speak(f"[EN] I have opened {app_name}.")
                return f"Opened {app_name}"
            else:
                is_open_cmd = False

        # 1.5. HIGH-SPEED VOLUME CONTROL
        if "volume" in cmd_lower:
            import re
            match = re.search(r'\d+', cmd_lower)
            if match:
                level = int(match.group())
                self.speak(f"[EN] Adjusting volume to {level}.")
                import pyautogui
                pyautogui.press('volumedown', presses=50)
                if level > 0:
                    pyautogui.press('volumeup', presses=level // 2)
                return f"Volume set to {level}%"

        # 2. HIGH-SPEED GUI MACROS (PyAutoGUI Keystrokes)
        for key, action in MACRO_CMDS.items():
            if key in cmd_lower:
                self.speak(f"[EN] I have executed the shortcut for {key}.")
                import pyautogui
                if action[0] == "hotkey":
                    pyautogui.hotkey(*action[1])
                elif action[0] == "press":
                    pyautogui.press(action[1][0])
                return f"Executed macro: {key}"

        # 3. ROUTE TO CLOUD ENGINE (Groq)
        cloud_triggers = ["open", "launch", "look", "screen", "see", "code", "unity", "search", "online", "who", "what", "where", "when", "why", "how", "price", "rank", "news", "weather", "find", "top", "look up", "time", "date", "tell me", "can you", "what is this", "image", "photo"]
        
        # If the user uploads an image, ALWAYS route to the cloud engine!
        if user_image or any(trigger in cmd_lower for trigger in cloud_triggers):
            search_triggers = ["price", "rank", "news", "weather", "search", "find", "top", "look up", "online", "today", "current"]
            use_search = any(trigger in cmd_lower for trigger in search_triggers)
            
            response = self.cloud.process_multimodal(command, use_search=use_search, include_screen=True, user_image=user_image)
            self.smart_speak(response)
            return response
            
        # 3. ROUTE TO LOCAL OS ENGINE (Ollama)
        intent = self.local.parse_intent(command)
        
        # AUTOMATIC FALLBACK: If Ollama is uninstalled/offline, route to Cloud instead of crashing
        if "offline" in intent.target.lower():
            response = self.cloud.process_multimodal(command, use_search=False, include_screen=True)
            self.smart_speak(response)
            return response

        print(f"Local Intent: {intent.action} | Target: {intent.target}")
        
        if intent.action == "TERMINATE":
            self.speak("Shutting down the Smart Remote server. Goodbye sir.")
            os._exit(0) # Force kills uvicorn
            
        elif intent.action == "CONVERSATION":
            tag = self.smart_speak(intent.target)
            
            return intent.target
            
        elif intent.action == "LAUNCH_APP":
            self.speak(f"Launching {intent.target}")
            subprocess.Popen(f'start "" "{intent.target}"', shell=True)
            return f"Launched {intent.target}"
            
        elif intent.action == "FIND_FILE":
            self.speak(f"Searching for {intent.target}...")
            path = find_file(intent.target)
            if path != "File not found.":
                self.speak("I found the file.")
                subprocess.Popen(f'explorer /select,"{path}"')
            else:
                self.speak("I could not find that file.")
            return path
            
        elif intent.action == "OS_COMMAND":
            self.speak("Executing system command.")
            os.system(intent.target)
            return "Command executed."
            
        return "Command completed."


    def process_command_stream(self, command: str, user_image: bytes = None):
        cmd_lower = command.lower().strip()
        from commands_db import EXIT_COMMANDS, WEB_APPS, WIN_APPS, MACRO_CMDS

        if "scan" in cmd_lower and "pdf" in cmd_lower:
            yield "[EN] Bypassing cloud API. Manually initializing offline PDF scanner...\n"
            import os
            import chromadb
            try:
                import PyPDF2
            except ImportError:
                yield "Please run: pip install PyPDF2"
                return
                
            desktop = os.path.join(os.environ.get("USERPROFILE"), "Desktop")
            client = chromadb.PersistentClient(path=os.path.join(os.environ.get("APPDATA"), "jarvis_memory"))
            collection = client.get_or_create_collection("desktop_pdfs")
            
            pdf_files = [f for f in os.listdir(desktop) if f.lower().endswith(".pdf")]
            if not pdf_files:
                yield "No PDFs found on the Desktop."
                return
            
            docs, metadatas, ids = [], [], []
            doc_id = 1
            for pdf_file in pdf_files:
                pdf_path = os.path.join(desktop, pdf_file)
                try:
                    with open(pdf_path, 'rb') as f:
                        reader = PyPDF2.PdfReader(f)
                        for page in reader.pages:
                            text = page.extract_text()
                            if text:
                                docs.append(text)
                                metadatas.append({"source": pdf_file})
                                ids.append(f"doc_{doc_id}")
                                doc_id += 1
                except Exception as e:
                    print(f"Failed to read {pdf_path}: {e}")
                    
            if docs:
                collection.add(documents=docs, metadatas=metadatas, ids=ids)
                yield f"Successfully indexed {len(pdf_files)} PDFs into the offline brain!"
            else:
                yield "PDFs found but no text could be extracted."
            return

        if user_image and ("copy" in cmd_lower or "paste" in cmd_lower or "clipboard" in cmd_lower):
            try:
                import win32clipboard
                from io import BytesIO
                from PIL import Image
                
                image = Image.open(BytesIO(user_image))
                output = BytesIO()
                image.convert("RGB").save(output, "BMP")
                data = output.getvalue()[14:]
                output.close()
                
                win32clipboard.OpenClipboard()
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
                win32clipboard.CloseClipboard()
                
                msg = "[EN] Image successfully transferred to your PC clipboard!"
                if "paste" in cmd_lower:
                    import pyautogui
                    pyautogui.hotkey('ctrl', 'v')
                    msg = "[EN] Image transferred and pasted into your active window!"
                
                self.speak(msg)
                yield msg
                return
            except Exception as e:
                yield f"**Error:** Could not copy image to clipboard: {e}"
                return

        if cmd_lower in EXIT_COMMANDS:
            msg = "[EN] Shutting down the Smart Remote server. Goodbye sir."
            self.speak(msg)
            yield msg
            import os
            os._exit(0)
            return
            
        is_open_cmd = False
        app_name = ""
        
        if cmd_lower.startswith("open ") or cmd_lower.startswith("launch "):
            is_open_cmd = True
            app_name = cmd_lower.replace("open ", "").replace("launch ", "").strip()
        elif " kholo" in cmd_lower:
            is_open_cmd = True
            app_name = cmd_lower.replace(" kholo", "").strip()
        elif " chalu karo" in cmd_lower:
            is_open_cmd = True
            app_name = cmd_lower.replace(" chalu karo", "").strip()
            
        if is_open_cmd and app_name:
            import re
            app_name = re.sub(r'[^a-zA-Z0-9 ]', '', app_name).strip()
            import difflib
            all_apps = list(WEB_APPS.keys()) + list(WIN_APPS.keys()) + list(MACRO_CMDS.keys())
            matches = difflib.get_close_matches(app_name, all_apps, n=1, cutoff=0.55)
            if matches:
                app_name = matches[0]

        if is_open_cmd and app_name:
            if ' in ' in app_name or ' with ' in app_name or '.' in app_name:
                is_open_cmd = False

        if is_open_cmd and app_name:
            import subprocess
            success = False
            if app_name in WEB_APPS:
                subprocess.Popen(f'start "" "{WEB_APPS[app_name]}"', shell=True)
                success = True
            elif app_name in WIN_APPS:
                subprocess.Popen(f'start "" "{WIN_APPS[app_name]}"', shell=True)
                success = True
            else:
                from system_tools import find_and_launch_app
                success = find_and_launch_app(app_name)
            
            if success:
                if "kholo" in cmd_lower or "chalu karo" in cmd_lower:
                    msg = f"[HI] ??? {app_name} ??? ??? ???"
                else:
                    msg = f"[EN] I have opened {app_name}."
                self.speak(msg)
                yield msg
                return
            else:
                is_open_cmd = False

        if "volume" in cmd_lower:
            import re
            match = re.search(r'\d+', cmd_lower)
            if match:
                vol = int(match.group())
                import pyautogui
                pyautogui.press('volumemute')
                pyautogui.press('volumemute')
                for _ in range(50):
                    pyautogui.press('volumedown')
                for _ in range(vol // 2):
                    pyautogui.press('volumeup')
                msg = f"[EN] Volume set to {vol}%."
                self.speak(msg)
                yield msg
                return

        for key, action in MACRO_CMDS.items():
            if key in cmd_lower:
                msg = f"[EN] I have executed the shortcut for {key}."
                self.speak(msg)
                yield msg
                import pyautogui
                if action[0] == "hotkey":
                    pyautogui.hotkey(*action[1])
                elif action[0] == "press":
                    pyautogui.press(action[1][0])
                return

        cloud_triggers = ["open", "launch", "look", "screen", "see", "code", "unity", "search", "online", "who", "what", "where", "when", "why", "how", "price", "rank", "news", "weather", "find", "top", "look up", "time", "date", "tell me", "can you", "what is this", "image", "photo"]
        
        if user_image or any(trigger in cmd_lower for trigger in cloud_triggers):
            search_triggers = ["price", "rank", "news", "weather", "search", "find", "top", "look up", "online", "today", "current"]
            use_search = any(trigger in cmd_lower for trigger in search_triggers)
            
            full_text = ""
            for chunk in self.cloud.process_multimodal(command, use_search=use_search, include_screen=True, user_image=user_image, stream=True, safe_mode=getattr(self, "safe_mode", False)):
                full_text += chunk
                yield chunk
            tag = self.smart_speak(full_text)
            return
            
        intent = self.local.parse_intent(command)
        
        if "offline" in intent.target.lower():
            full_text = ""
            for chunk in self.cloud.process_multimodal(command, use_search=False, include_screen=True, stream=True, safe_mode=getattr(self, "safe_mode", False)):
                full_text += chunk
                yield chunk
            tag = self.smart_speak(full_text)
            return

        if intent.action == "TERMINATE":
            msg = "Shutting down the Smart Remote server. Goodbye sir."
            self.speak(msg)
            yield msg
            import os
            os._exit(0)
            return
            
        elif intent.action == "CONVERSATION":
            tag = self.smart_speak(intent.target)
            yield intent.target
            return
            
        elif intent.action == "LAUNCH_APP":
            msg = f"Launching {intent.target}"
            self.speak(msg)
            yield msg
            import subprocess
            subprocess.Popen(f'start "" "{intent.target}"', shell=True)
            return
            
        elif intent.action == "FIND_FILE":
            msg = f"Searching for {intent.target}..."
            self.speak(msg)
            yield msg
            from system_tools import find_file
            path = find_file(intent.target)
            if path != "File not found.":
                msg2 = "\nI found the file."
                self.speak(msg2)
                yield msg2
                import subprocess
                subprocess.Popen(f'explorer /select,"{path}"')
            else:
                msg2 = "\nI could not find that file."
                self.speak(msg2)
                yield msg2
            return
            
        elif intent.action == "OS_COMMAND":
            msg = "Executing system command."
            self.speak(msg)
            yield msg
            import os
            os.system(intent.target)
            return
