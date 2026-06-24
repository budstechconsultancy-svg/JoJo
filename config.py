"""
Configuration Settings for Jojo AI Voice Assistant.
Manages color palettes, fonts, Google Gemini, ElevenLabs, wake-word/exit triggers, database links, and video cache folders.
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env if present
load_dotenv()

TESTING = False


# =====================================================================
# Gemini API Settings
# =====================================================================
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


# =====================================================================
# ElevenLabs Text-to-Speech (TTS) Settings
# =====================================================================
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
# Default premium calm Indian male voice (Aaditya)
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "MbS9nsh44HIwAcjGIOe2") 

# =====================================================================
# Database & Cache Locations
# =====================================================================
DATABASE_FILE = "database.json"
CACHE_DIR = "jojo_cache"
EMOTION_LOG_FILE = os.path.join(CACHE_DIR, "emotion_log.json")

# =====================================================================
# Salutations & Exit Triggers
# =====================================================================
# List of final salutations in multiple languages that trigger exit confirmation
EXIT_WORDS = [
    "goodbye", "bye bye", "bye", "tata", "farewell", "see you", "see ya", "exit", "quit", "shutdown", "turn off",
    "adios", "chao", "hasta la vista", "au revoir", "sayonara", "alvida", "khuda hafiz"
]

CONFIRMATION_YES_WORDS = ["yes", "yeah", "confirm", "shut down", "exit", "yep", "do it", "sure"]
CONFIRMATION_NO_WORDS = ["no", "cancel", "stay", "nope", "dont", "do not", "go back"]

# =====================================================================
# Visual Tokens (Obsidian Theme & Glowing State Color Palette)
# =====================================================================
BG_DARK = "#0d0d10"        # Deep void black
BG_CARD = "#16161f"        # Sleek slate card container
FG_WHITE = "#f8f9fa"       # Bright readable text
FG_SILVER = "#a0a4b8"      # Cool silver subtexts

# Dynamic status colors (Anime eyes glow colors)
COLOR_STANDBY = "#00f0ff"  # Electric neon cyan (IDLE/Standby)
COLOR_LISTENING = "#39ff14"# Acid neon green (Listening)
COLOR_THINKING = "#ffeb3b" # Vibrant solar yellow (Thinking)
COLOR_SPEAKING = "#e040fb" # Neon pink/purple (Speaking)
COLOR_ERROR = "#ff1744"    # Brilliant scarlet red (Error diagnostic mode)

# Eyeball geometry settings (Sophisticated Anime style)
EYE_WIDTH = 55
EYE_HEIGHT = 75
EYE_GAP = 160
PUPIL_SCALE_X = 0.6
PUPIL_SCALE_Y = 0.75

# =====================================================================
# Audio Interfacing Settings
# =====================================================================
DEFAULT_TTS_ENGINE = os.getenv("DEFAULT_TTS_ENGINE", "elevenlabs").lower()
TTS_RATE = int(os.getenv("TTS_RATE", 150))
TTS_VOLUME = float(os.getenv("TTS_VOLUME", 1.0))
TEMP_AUDIO_FILE = "jojo_response_temp.mp3"

# Speech-to-Text (STT) Parameters
AMBIENT_ADJUST_DURATION = 0.3
SPEECH_ENERGY_THRESHOLD = 250
DYNAMIC_ENERGY_THRESHOLD = True
STT_LANGUAGE = "en-US"
MIC_TIMEOUT = 15.0
PHRASE_TIME_LIMIT = 25.0
PAUSE_THRESHOLD = 0.8      # Maximum pause duration between words allowed for faster response


# =====================================================================
# Camera & Emotion Tracking Settings
# =====================================================================
CAMERA_DEVICE_INDEX = 0    # Default integrated web camera or Pi Camera
CAMERA_FRAME_WIDTH = 320   # Lower res for faster processing in background thread
CAMERA_FRAME_HEIGHT = 240
EMOTION_ANALYSIS_INTERVAL = 0.5 # Analyze facial emotions every 500ms

# =====================================================================
# Security & Access Control Gaps Settings
# =====================================================================
STAFF_PIN = "1234"              # Security Passcode for HIPAA compliance
EMR_SYNC_SIMULATOR = True       # Simulate cloud synchronization
PAIN_SCALE_THRESHOLD = 6        # Alert trigger threshold (1-10 Wong-Baker scale)
VAD_BARGE_IN_THRESHOLD = 1500   # Volume amplitude above ambient triggering barge-in interrupt
