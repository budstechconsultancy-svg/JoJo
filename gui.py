"""
GUI Implementation for Jojo AI Voice Assistant.
Renders an animated "Anime Eyes" social robot face optimized for 3.5-inch LCDs (480x320) and PC displays.
Features perpetual always-on listening, standby blinking, eyebrow-raising attention,
detected emotion indicator card, and a safe exit confirmation prompt.
"""

import os
import sys
import time
import math
import random
import threading
import tkinter as tk
from tkinter import messagebox

import config
from audio_handler import (
    AudioHandler, 
    MicrophoneNotFoundError, 
    EmptySpeechError, 
    InternetConnectionError, 
    AudioPlaybackError
)
from assistant import AIAssistant, GeminiAPIKeyError, GeminiRequestError
from camera_handler import CameraHandler

class JojoGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Jojo Robot Assistant")
        self.root.geometry("480x320")
        self.root.configure(bg=config.BG_DARK)
        self.root.resizable(False, False)

        # Core handlers
        self.audio = AudioHandler()
        self.ai = AIAssistant()
        self.camera = CameraHandler()

        # Thread & loop management
        self.worker_thread = None
        self.is_running_loop = False
        
        # State: IDLE (Standby), LISTENING, THINKING, SPEAKING, CONFIRM_EXIT, ERROR
        self.current_state = "IDLE"
        self.sub_state_msg = "Initializing..."
        self.detected_emotion = "Neutral"
        
        # Lock screen configuration (HIPAA Compliance)
        self.is_locked = not getattr(config, "TESTING", False)
        
        # Animation parameters
        self.anim_step = 0
        self.is_blinking = False
        self.look_offset_x = 0
        self.look_offset_y = 0
        self.eye_pulse_scale = 1.0

        # Exit confirmation flags
        self.confirm_exit_clicked = False
        self.cancel_exit_clicked = False

        # Build UI layout
        self.create_widgets()

        # Bind visual assets to barge-in interrupts
        self.face_canvas.bind("<Button-1>", self.trigger_user_interrupt)
        self.info_card.bind("<Button-1>", self.trigger_user_interrupt)
        self.response_text.bind("<Button-1>", self.trigger_user_interrupt)
        self.root.bind("<Key>", self.trigger_user_interrupt)

        # Start background threads and animations if not in testing mode
        if not getattr(config, "TESTING", False):
            # Set eyes locked closed and present lock keypad overlay
            self.is_blinking = True
            self.show_pin_screen()

    def create_widgets(self):
        """Builds a compact 480x320 layout with Anime Eyes and status updates."""
        
        # --- Top status panel ---
        self.header_frame = tk.Frame(self.root, bg=config.BG_DARK)
        self.header_frame.pack(fill=tk.X, pady=(4, 0), padx=10)
        
        self.title_lbl = tk.Label(
            self.header_frame, 
            text="JOJO PATIENT ASSISTANT", 
            font=("Helvetica", 9, "bold"), 
            fg=config.FG_SILVER, 
            bg=config.BG_DARK
        )
        self.title_lbl.pack(side=tk.LEFT)
        
        # Status Label (Standby, Listening, etc.)
        self.status_lbl = tk.Label(
            self.header_frame, 
            text="Jojo Standby", 
            font=("Helvetica", 9, "bold"), 
            fg=config.COLOR_STANDBY, 
            bg=config.BG_DARK
        )
        self.status_lbl.pack(side=tk.RIGHT)

        # --- Anime Face Visualizer Canvas ---
        self.face_canvas = tk.Canvas(
            self.root, 
            width=460, 
            height=145, 
            bg=config.BG_DARK, 
            bd=0, 
            highlightthickness=0
        )
        self.face_canvas.pack(pady=(2, 2), padx=10)

        # --- Bottom display card (Response & Emotion Telemetry) ---
        self.info_card = tk.Frame(self.root, bg=config.BG_CARD, bd=0, relief=tk.FLAT)
        self.info_card.pack(fill=tk.BOTH, expand=True, padx=10, pady=(2, 6))
        
        # Telemetry container for patient feedback (emotion & pain rating)
        self.telemetry_frame = tk.Frame(self.info_card, bg=config.BG_CARD)
        self.telemetry_frame.pack(fill=tk.X, padx=12, pady=(4, 0))

        self.emotion_lbl = tk.Label(
            self.telemetry_frame,
            text="EMOTION: NEUTRAL",
            font=("Helvetica", 8, "bold"),
            fg=config.COLOR_STANDBY,
            bg=config.BG_CARD
        )
        self.emotion_lbl.pack(side=tk.LEFT)

        self.pain_lbl = tk.Label(
            self.telemetry_frame,
            text="PAIN: 1/10 (Mild/Normal)",
            font=("Helvetica", 8, "bold"),
            fg=config.COLOR_STANDBY,
            bg=config.BG_CARD
        )
        self.pain_lbl.pack(side=tk.RIGHT)
        
        self.response_text = tk.Text(
            self.info_card, 
            font=("Helvetica", 10), 
            fg=config.FG_WHITE, 
            bg=config.BG_CARD, 
            bd=0, 
            wrap=tk.WORD, 
            highlightthickness=0
        )
        self.response_text.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 4))
        self.response_text.insert(tk.END, "Continuous Listening active. Plug in your USB mic and say hello...")
        self.response_text.config(state=tk.DISABLED)

        # --- Exit Confirmation Action Buttons Frame (Initially Hidden) ---
        self.exit_action_frame = tk.Frame(self.info_card, bg=config.BG_CARD)
        
        self.yes_btn = tk.Button(
            self.exit_action_frame,
            text="YES, EXIT JOJO",
            font=("Helvetica", 10, "bold"),
            fg="#ffffff",
            bg="#d32f2f", # Warning/Stop Red
            activeforeground="#ffffff",
            activebackground="#b71c1c",
            relief=tk.FLAT,
            bd=0,
            padx=18,
            pady=6,
            command=self.confirm_exit_action
        )
        self.yes_btn.pack(side=tk.LEFT, padx=15, expand=True)

        self.no_btn = tk.Button(
            self.exit_action_frame,
            text="NO, KEEP GOING",
            font=("Helvetica", 10, "bold"),
            fg="#ffffff",
            bg="#2e7d32", # Go Green
            activeforeground="#ffffff",
            activebackground="#1b5e20",
            relief=tk.FLAT,
            bd=0,
            padx=18,
            pady=6,
            command=self.cancel_exit_action
        )
        self.no_btn.pack(side=tk.RIGHT, padx=15, expand=True)

    # =====================================================================
    # Anime Face Rendering Loop
    # =====================================================================

    def update_animations(self):
        """Redraws the sophisticated anime-style eyes on the canvas."""
        self.anim_step += 1
        self.face_canvas.delete("all")
        
        # Pull emotion telemetry from camera thread
        self.detected_emotion = self.camera.current_emotion
        self.emotion_lbl.config(
            text=f"PATIENT EMOTION: {self.detected_emotion.upper()}",
            fg=self._get_emotion_color(self.detected_emotion)
        )
        
        # Pull clinical pain score (Wong-Baker 1-10 Scale)
        pain_score = getattr(self.camera, "current_pain_score", 1)
        pain_desc = "Mild/Normal"
        pain_color = config.COLOR_STANDBY
        if pain_score >= config.PAIN_SCALE_THRESHOLD:
            pain_color = config.COLOR_ERROR
            pain_desc = "SEVERE ALERT"
        elif pain_score >= 4:
            pain_color = config.COLOR_THINKING
            pain_desc = "Moderate"
            
        self.pain_lbl.config(
            text=f"PAIN: {pain_score}/10 ({pain_desc})",
            fg=pain_color
        )

        # Base centers
        lc_x, lc_y = 150, 75
        rc_x, rc_y = 310, 75
        
        # State Mapping
        color = config.COLOR_STANDBY
        eyebrow_lift = 0
        eyebrow_slant = 0
        draw_eyebrows = True
        
        if self.current_state == "IDLE":
            color = config.COLOR_STANDBY
            self.eye_pulse_scale = 1.0 + math.sin(self.anim_step * 0.05) * 0.015
            self.look_offset_x = 0
            self.look_offset_y = 0
            eyebrow_lift = 0
            eyebrow_slant = 0

        elif self.current_state == "LISTENING":
            color = config.COLOR_LISTENING
            self.eye_pulse_scale = 1.05
            self.look_offset_x = 0
            self.look_offset_y = -3
            # Active raise!
            eyebrow_lift = -12
            eyebrow_slant = 5

        elif self.current_state == "THINKING":
            color = config.COLOR_THINKING
            self.eye_pulse_scale = 1.0
            # Looking left-and-right
            self.look_offset_x = math.sin(self.anim_step * 0.18) * 14
            self.look_offset_y = 0
            eyebrow_lift = -3
            eyebrow_slant = 2

        elif self.current_state == "SPEAKING":
            color = config.COLOR_SPEAKING
            # Pulsate sync
            self.eye_pulse_scale = 1.0 + math.sin(self.anim_step * 0.28) * 0.07
            self.look_offset_x = 0
            self.look_offset_y = math.cos(self.anim_step * 0.15) * 3
            eyebrow_lift = -2
            eyebrow_slant = 0

        elif self.current_state == "CONFIRM_EXIT":
            color = config.COLOR_THINKING
            self.eye_pulse_scale = 0.95
            self.look_offset_x = 0
            self.look_offset_y = 2
            # Slanted sad/concerned brows
            eyebrow_lift = 2
            eyebrow_slant = -8

        elif self.current_state == "ERROR":
            color = config.COLOR_ERROR
            self.eye_pulse_scale = 0.9
            self.look_offset_x = 0
            self.look_offset_y = 4
            eyebrow_lift = 5
            eyebrow_slant = -12

        # Scale eye sizes
        w = int(config.EYE_WIDTH * self.eye_pulse_scale)
        h = int(config.EYE_HEIGHT * self.eye_pulse_scale)

        if self.is_blinking:
            # Eyes closed to flat lines
            h = 3

        # Draw left and right eyes
        self._draw_anime_eye(lc_x, lc_y, w, h, color)
        self._draw_anime_eye(rc_x, rc_y, w, h, color)

        # Draw eyebrows
        if draw_eyebrows and not self.is_blinking:
            # Left Eyebrow (curves slightly upward or downward based on slant)
            self.face_canvas.create_line(
                lc_x - w - 8, lc_y - h - 10 + eyebrow_lift + eyebrow_slant,
                lc_x + w + 8, lc_y - h - 16 + eyebrow_lift - eyebrow_slant,
                fill=color, width=4, smooth=True, capstyle=tk.ROUND
            )
            # Right Eyebrow
            self.face_canvas.create_line(
                rc_x - w - 8, rc_y - h - 16 + eyebrow_lift - eyebrow_slant,
                rc_x + w + 8, rc_y - h - 10 + eyebrow_lift + eyebrow_slant,
                fill=color, width=4, smooth=True, capstyle=tk.ROUND
            )

        # 25 FPS update rate
        self.root.after(40, self.update_animations)

    def _draw_anime_eye(self, cx, cy, w, h, color):
        """Helper to render a sophisticated, glossy anime eyeball structure."""
        if self.is_blinking:
            # Draw simple horizontal blink line
            self.face_canvas.create_line(
                cx - w, cy, cx + w, cy,
                fill=color, width=5, capstyle=tk.ROUND
            )
            return

        # 1. Eyelash outline / Upper lid shadow
        self.face_canvas.create_oval(
            cx - w - 2, cy - h - 2,
            cx + w + 2, cy + h + 2,
            fill="#121216", outline=color, width=2
        )

        # 2. Main Stylized vertical Iris
        iris_w = int(w * 0.82)
        self.face_canvas.create_oval(
            cx - iris_w, cy - h,
            cx + iris_w, cy + h,
            fill=color, outline=""
        )

        # 3. Inner Pupil (Vertical oval)
        pupil_w = int(iris_w * config.PUPIL_SCALE_X)
        pupil_h = int(h * config.PUPIL_SCALE_Y)
        p_cx = cx + self.look_offset_x
        p_cy = cy + self.look_offset_y
        
        self.face_canvas.create_oval(
            p_cx - pupil_w, p_cy - pupil_h,
            p_cx + pupil_w, p_cy + pupil_h,
            fill="#050508", outline=""
        )

        # 4. Glossy highlights (Sophisticated Anime Style)
        # Primary highlight (top-left, large)
        hl1_r = int(iris_w * 0.3)
        self.face_canvas.create_oval(
            p_cx - hl1_r - 4, p_cy - hl1_r - 8,
            p_cx - 4, p_cy - 8,
            fill="#ffffff", outline=""
        )
        
        # Secondary highlight (bottom-right, small)
        hl2_r = int(iris_w * 0.16)
        self.face_canvas.create_oval(
            p_cx + 4, p_cy + 10,
            p_cx + 4 + hl2_r*2, p_cy + 10 + hl2_r*2,
            fill="#ffffff", outline=""
        )

    def _get_emotion_color(self, emotion: str) -> str:
        """Returns visual status colors mapped to detected facial expressions."""
        if emotion == "Happy":
            return config.COLOR_LISTENING
        elif emotion == "Sad":
            return config.COLOR_SPEAKING
        elif emotion == "Surprised":
            return config.COLOR_STANDBY
        elif emotion == "Angry":
            return config.COLOR_ERROR
        return config.COLOR_STANDBY

    def schedule_next_blink(self):
        """Triggers irregular realistic blinking intervals."""
        if self.current_state in ["IDLE", "LISTENING", "CONFIRM_EXIT"]:
            self.is_blinking = True
            self.root.after(140, self._restore_eyes)
        
        delay = random.randint(2000, 4500)
        self.root.after(delay, self.schedule_next_blink)

    def _restore_eyes(self):
        self.is_blinking = False

    # =====================================================================
    # Thread Safe GUI Mutators
    # =====================================================================

    def set_gui_state(self, state: str, sub_msg: str):
        self.current_state = state
        self.sub_state_msg = sub_msg
        
        color = config.COLOR_STANDBY
        if state == "LISTENING":
            color = config.COLOR_LISTENING
        elif state == "THINKING":
            color = config.COLOR_THINKING
        elif state == "SPEAKING":
            color = config.COLOR_SPEAKING
        elif state == "CONFIRM_EXIT":
            color = config.COLOR_THINKING
        elif state == "ERROR":
            color = config.COLOR_ERROR
            
        self.status_lbl.config(text=f"Jojo {state.title()}", fg=color)

    def write_response_text(self, text: str):
        self.response_text.config(state=tk.NORMAL)
        self.response_text.delete("1.0", tk.END)
        self.response_text.insert(tk.END, text)
        self.response_text.config(state=tk.DISABLED)

    # =====================================================================
    # Background Worker loop coordinator
    # =====================================================================

    def start_voice_assistant(self):
        if self.is_running_loop:
            return
        self.is_running_loop = True
        self.worker_thread = threading.Thread(target=self._continuous_loop_worker, daemon=True)
        self.worker_thread.start()

    def _continuous_loop_worker(self):
        """Perpetual listening loop running in background."""
        print("[*] Jojo Voice Assistant thread launched.")
        
        while True:
            try:
                # 1. Listen
                self.root.after(0, lambda: self.set_gui_state("IDLE", "Standby"))
                
                def progress_callback(msg):
                    self.root.after(0, lambda: self.set_gui_state("LISTENING", msg))

                user_speech = self.audio.listen_and_recognize(
                    timeout=config.MIC_TIMEOUT,
                    phrase_limit=config.PHRASE_TIME_LIMIT,
                    state_callback=progress_callback
                )
                
                print(f"[Speech]: {user_speech}")

                # 2. Check for final salutations
                if any(word in user_speech.lower() for word in config.EXIT_WORDS):
                    # Enter Exit Confirmation loop!
                    self._run_exit_confirmation_flow()
                    continue

                # 3. Process database query
                self.root.after(0, lambda: self.set_gui_state("THINKING", "Querying..."))
                
                def assistant_callback(msg):
                    self.root.after(0, lambda: self.set_gui_state("THINKING", msg))
                
                # Fetch Gemini reply (incorporating current facial emotion cache)
                reply = self.ai.generate_response(
                    user_prompt=user_speech,
                    state_callback=assistant_callback,
                    current_emotion=self.detected_emotion
                )
                
                self.root.after(0, lambda: self.write_response_text(reply))

                # 4. Speak reply
                self.root.after(0, lambda: self.set_gui_state("SPEAKING", "Synthesizing..."))
                self.root.after(0, lambda: self.write_response_text(
                    f"[TAPPING SCREEN INTERRUPTS JOJO & LISTENS]\n\n{reply}"
                ))
                
                def speak_callback(msg):
                    self.root.after(0, lambda: self.set_gui_state("SPEAKING", msg))
                    
                self.audio.speak(reply, state_callback=speak_callback)

            except EmptySpeechError:
                # Normal micro-delay on quiet room
                self.root.after(0, lambda: self.set_gui_state("IDLE", "Standby"))
                time.sleep(0.3)
                continue
                
            except (MicrophoneNotFoundError, InternetConnectionError) as hw_err:
                self.root.after(0, lambda: self.handle_worker_exception(hw_err))
                self.root.after(0, lambda: self.set_gui_state("ERROR", "Hardware Failure"))
                time.sleep(4.0)
                
            except Exception as e:
                self.root.after(0, lambda: self.handle_worker_exception(e))
                self.root.after(0, lambda: self.set_gui_state("ERROR", "Error"))
                time.sleep(3.0)

            if getattr(config, "TESTING", False):
                break

            time.sleep(0.1)

    def confirm_exit_action(self):
        """Sets flag to exit application instantly."""
        print("[!] YES button clicked. Exiting Jojo immediately.")
        self.confirm_exit_clicked = True

    def cancel_exit_action(self):
        """Sets flag to cancel exit sequence."""
        print("[*] NO button clicked. Restoring database operations.")
        self.cancel_exit_clicked = True
        self.audio.stop_speak()

    def trigger_user_interrupt(self, event=None):
        """Halts Jojo's voice output so she can listen immediately."""
        if self.current_state == "SPEAKING":
            print("[*] User interaction barge-in: stopping speech output.")
            self.audio.stop_speak()

    def _run_exit_confirmation_flow(self):
        """Runs the interactive visual and verbal confirmation flow."""
        print("[!] Exit trigger detected. Prompting final confirmation.")
        self.root.after(0, lambda: self.set_gui_state("CONFIRM_EXIT", "Confirm exit?"))
        
        self.confirm_exit_clicked = False
        self.cancel_exit_clicked = False

        # Show buttons in the UI
        self.root.after(0, lambda: self.exit_action_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(2, 6)))

        confirm_text = "Are you sure you want to exit Jojo? Tap a button or say yes or no."
        self.root.after(0, lambda: self.write_found_dialogue(confirm_text))
        
        # Play the confirmation question via ElevenLabs/fallback
        self.audio.speak(confirm_text)

        # Wait loop check for clicks or voice confirmation
        if self.confirm_exit_clicked:
            self._execute_exit()
            return
        if self.cancel_exit_clicked:
            self._execute_cancel()
            return

        try:
            def confirm_listener(msg):
                self.root.after(0, lambda: self.set_gui_state("CONFIRM_EXIT", msg))
                
            ans = self.audio.listen_and_recognize(
                timeout=5.0,
                phrase_limit=4.0,
                state_callback=confirm_listener
            )
            print(f"[Confirmation Speech]: {ans}")
            
            # Check flags again in case they clicked during the listen block
            if self.confirm_exit_clicked:
                self._execute_exit()
                return
            if self.cancel_exit_clicked:
                self._execute_cancel()
                return

            if any(word in ans.lower() for word in config.CONFIRMATION_YES_WORDS):
                self._execute_exit()
            else:
                self._execute_cancel()
                
        except Exception:
            # Auto cancel if user does not speak or network drops, unless they clicked YES
            if self.confirm_exit_clicked:
                self._execute_exit()
            else:
                self._execute_cancel()

    def _execute_exit(self):
        self.audio.speak("Goodbye. Shutting down Jojo database assistant.")
        self.camera.stop_recording() # Clears video cache folder!
        self.root.after(0, self.root.destroy)
        sys.exit(0)

    def _execute_cancel(self):
        self.audio.speak("Cancellation detected. Returning to database operations.")
        self.root.after(0, lambda: self.exit_action_frame.pack_forget())
        self.root.after(0, lambda: self.set_gui_state("IDLE", "Standby"))
        self.root.after(0, lambda: self.write_response_text("Returned to Standby. Speak to Jojo..."))

    def write_found_dialogue(self, text: str):
        self.write_response_text(text)

    def handle_worker_exception(self, exc: Exception):
        title = type(exc).__name__
        msg = str(exc)
        
        tips = ""
        if isinstance(exc, MicrophoneNotFoundError):
            tips = "Plug in your USB microphone card and verify device index outputs."
        elif isinstance(exc, InternetConnectionError):
            tips = "Check Wi-Fi network routing. Gemini API requires cloud access."
        elif isinstance(exc, GeminiAPIKeyError):
            tips = "Ensure GEMINI_API_KEY is configured inside your local .env configuration file."
        elif isinstance(exc, GeminiRequestError):
            tips = "Verify network connections or query allowance limits."
        else:
            tips = "Inspect console output logs for stack traces."
            
        error_message = (
            f"⚠️ SYSTEM ERROR: {title}\n"
            f"Details: {msg}\n\n"
            f"💡 Quick Tips:\n{tips}"
        )
        self.write_response_text(error_message)

    def show_pin_screen(self):
        """Displays secure passcode overlay (HIPAA Lock Screen)."""
        self.pin_frame = tk.Frame(self.root, bg=config.BG_DARK)
        self.pin_frame.place(x=0, y=0, width=480, height=320)
        
        lbl_title = tk.Label(
            self.pin_frame,
            text="SECURE ACCESS LOCK",
            font=("Helvetica", 11, "bold"),
            fg=config.FG_WHITE,
            bg=config.BG_DARK
        )
        lbl_title.pack(pady=(12, 2))
        
        lbl_sub = tk.Label(
            self.pin_frame,
            text="Enter Staff PIN to access patient database",
            font=("Helvetica", 8),
            fg=config.FG_SILVER,
            bg=config.BG_DARK
        )
        lbl_sub.pack(pady=(0, 6))
        
        self.pin_var = tk.StringVar()
        self.pin_entry = tk.Entry(
            self.pin_frame,
            textvariable=self.pin_var,
            font=("Helvetica", 14, "bold"),
            show="*",
            justify="center",
            bg=config.BG_CARD,
            fg=config.COLOR_STANDBY,
            insertbackground=config.FG_WHITE,
            bd=0,
            width=8
        )
        self.pin_entry.pack(pady=6)
        
        keypad_grid = tk.Frame(self.pin_frame, bg=config.BG_DARK)
        keypad_grid.pack()
        
        buttons = [
            '1', '2', '3',
            '4', '5', '6',
            '7', '8', '9',
            'Clear', '0', 'Unlock'
        ]
        
        for index, btn_text in enumerate(buttons):
            row = index // 3
            col = index % 3
            
            action = lambda val=btn_text: self.press_keypad(val)
            
            btn_bg = config.BG_CARD
            btn_fg = config.FG_WHITE
            if btn_text == "Unlock":
                btn_bg = "#2e7d32"
            elif btn_text == "Clear":
                btn_bg = "#d32f2f"
                
            btn = tk.Button(
                keypad_grid,
                text=btn_text,
                font=("Helvetica", 9, "bold"),
                bg=btn_bg,
                fg=btn_fg,
                activebackground=config.BG_DARK,
                activeforeground=config.FG_WHITE,
                bd=0,
                width=8,
                height=1,
                command=action
            )
            btn.grid(row=row, column=col, padx=4, pady=3)

    def press_keypad(self, key):
        """Processes key entry triggers on the secure PIN keypad."""
        if key == "Clear":
            self.pin_var.set("")
        elif key == "Unlock":
            entered_pin = self.pin_var.get()
            if self.ai.verify_pin(entered_pin):
                # Clean up lock screen and trigger system activation
                self.pin_frame.destroy()
                self.is_locked = False
                self.is_blinking = False
                
                self.camera.start_recording()
                self.update_animations()
                self.schedule_next_blink()
                self.root.after(800, self.start_voice_assistant)
            else:
                self.pin_var.set("")
                messagebox.showerror("Access Denied", "Incorrect PIN code. HIPAA database access denied.")
        else:
            if len(self.pin_var.get()) < 4:
                self.pin_var.set(self.pin_var.get() + key)
