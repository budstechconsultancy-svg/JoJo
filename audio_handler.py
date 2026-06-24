"""
Audio Handler for Jojo AI Voice Assistant.
Implements Speech-to-Text (STT) and Text-to-Speech (TTS) integrations
supporting background noise cancellation, ElevenLabs premium synthesis, and thread safety.
"""

import os
import time
import requests
import speech_recognition as sr
import config

class MicrophoneNotFoundError(Exception):
    pass

class EmptySpeechError(Exception):
    pass

class InternetConnectionError(Exception):
    pass

class AudioPlaybackError(Exception):
    pass


class AudioHandler:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold = config.SPEECH_ENERGY_THRESHOLD
        self.recognizer.dynamic_energy_threshold = config.DYNAMIC_ENERGY_THRESHOLD
        
        self._offline_engine = None
        self._pygame_initialized = False
        self.interrupt_active = False

    def _get_offline_engine(self):
        """Lazily load pyttsx3 offline engine for thread safety and memory optimization."""
        if self._offline_engine is None:
            try:
                import pyttsx3
                self._offline_engine = pyttsx3.init()
                self._offline_engine.setProperty('rate', config.TTS_RATE)
                self._offline_engine.setProperty('volume', config.TTS_VOLUME)
                
                # Set voice to male if available
                voices = self._offline_engine.getProperty('voices')
                for voice in voices:
                    gender = getattr(voice, 'gender', '').lower()
                    name = getattr(voice, 'name', '').lower()
                    if gender == 'male' or 'male' in name or 'm' in name:
                        self._offline_engine.setProperty('voice', voice.id)
                        break
            except Exception as e:
                raise AudioPlaybackError(
                    f"Failed to load offline speech synthesizer (pyttsx3). "
                    f"On Raspberry Pi, please run: 'sudo apt install espeak'. Details: {e}"
                )
        return self._offline_engine

    def _init_pygame_mixer(self):
        """Lazily initialize the Pygame mixer for MP3 audio playback."""
        if not self._pygame_initialized:
            try:
                import pygame
                pygame.mixer.init()
                self._pygame_initialized = True
            except Exception as e:
                raise AudioPlaybackError(f"Failed to load system sound mixer: {e}")

    def listen_and_recognize(self, timeout=None, phrase_limit=None, state_callback=None) -> str:
        """
        Polls default microphone input, calibrates ambient volumes, and transcribes audio.
        Designed to be executed in worker threads to prevent GUI thread blockages.
        """
        # 1. Device Presence Check
        try:
            mic_list = sr.Microphone.list_microphone_names()
            if not mic_list:
                raise MicrophoneNotFoundError("No audio input devices detected.")
        except Exception as e:
            if isinstance(e, MicrophoneNotFoundError):
                raise
            raise MicrophoneNotFoundError(f"Hardware error polling sound cards: {e}")

        # 2. Open Mic Device & Record
        try:
            mic = sr.Microphone()
        except Exception as e:
            raise MicrophoneNotFoundError(f"Default microphone port is locked or inaccessible. ({e})")

        with mic as source:
            if state_callback:
                state_callback("Calibrating...")
            try:
                self.recognizer.adjust_for_ambient_noise(source, duration=config.AMBIENT_ADJUST_DURATION)
            except Exception:
                pass # Calibration error is non-fatal

            if state_callback:
                state_callback("Listening...")
            
            # Configure pauses to accommodate slower elderly speech
            self.recognizer.pause_threshold = config.PAUSE_THRESHOLD
            self.recognizer.phrase_threshold = 0.3
            self.recognizer.non_speaking_duration = 0.5
            
            t_out = timeout if timeout is not None else config.MIC_TIMEOUT
            p_lim = phrase_limit if phrase_limit is not None else config.PHRASE_TIME_LIMIT

            try:
                audio_data = self.recognizer.listen(
                    source,
                    timeout=t_out,
                    phrase_time_limit=p_lim
                )
            except sr.WaitTimeoutError:
                raise EmptySpeechError("Listening timed out. No speech detected.")
            except OSError as e:
                raise MicrophoneNotFoundError(f"Microphone connection was lost: {e}")

        # 3. Transcribe Audio
        if state_callback:
            state_callback("Recognizing...")
            
        try:
            text = self.recognizer.recognize_google(audio_data, language=config.STT_LANGUAGE)
            text = text.strip()
            if not text:
                raise EmptySpeechError("Speech was too quiet to parse.")
            return text
        except sr.UnknownValueError:
            raise EmptySpeechError("Audio captured but could not decipher words.")
        except sr.RequestError as e:
            raise InternetConnectionError(f"Speech recognition online server down. Check network. ({e})")
        except Exception as e:
            raise EmptySpeechError(f"Transcription error: {e}")

    def _stop_all_audio(self):
        """Stops active playbacks from both Pygame and Pyttsx3/offline engines."""
        try:
            import pygame
            if self._pygame_initialized and pygame.mixer.music.get_busy():
                pygame.mixer.music.stop()
                if hasattr(pygame.mixer.music, 'unload'):
                    try:
                        pygame.mixer.music.unload()
                    except Exception:
                        pass
        except Exception:
            pass

        if self._offline_engine is not None:
            try:
                self._offline_engine.stop()
            except Exception:
                pass

    def stop_speak(self):
        """Interrupts any active audio playback instantly."""
        self.interrupt_active = True
        self._stop_all_audio()

    def speak(self, text: str, state_callback=None):
        """
        Converts response string into output sound using premium ElevenLabs voice.
        Falls back to local/offline synthesizer gracefully if keys are missing or limits hit.
        """
        self.interrupt_active = False
        if not text.strip():
            return

        if state_callback:
            state_callback("Speaking...")

        audio_path = os.path.abspath(config.TEMP_AUDIO_FILE)

        # Stop any ongoing playback and clean up lingering files
        self._stop_all_audio()
        if os.path.exists(audio_path):
            try:
                os.remove(audio_path)
            except Exception:
                pass

        synthesized = False

        # Option A: Premium ElevenLabs Synthesis
        if config.DEFAULT_TTS_ENGINE == "elevenlabs" and config.ELEVENLABS_API_KEY.strip():
            try:
                url = f"https://api.elevenlabs.io/v1/text-to-speech/{config.ELEVENLABS_VOICE_ID}"
                headers = {
                    "Accept": "audio/mpeg",
                    "Content-Type": "application/json",
                    "xi-api-key": config.ELEVENLABS_API_KEY
                }
                data = {
                    "text": text,
                    "model_id": "eleven_multilingual_v2",
                    "voice_settings": {
                        "stability": 0.45,
                        "similarity_boost": 0.85,
                        "style": 0.05,
                        "use_speaker_boost": True
                    }
                }
                
                # Query ElevenLabs API directly via requests
                response = requests.post(url, json=data, headers=headers, timeout=12)
                
                if response.status_code == 200:
                    with open(audio_path, 'wb') as f:
                        f.write(response.content)
                    synthesized = True
                else:
                    print(f"Warning: ElevenLabs API returned status code {response.status_code}. Falling back...")
            except Exception as e:
                print(f"Warning: ElevenLabs query failed: {e}. Falling back...")

        # Option B: Online Basic TTS (gTTS) - Basic backup online engine
        if not synthesized:
            try:
                if state_callback:
                    state_callback("Fallback TTS...")
                from gtts import gTTS
                tts = gTTS(text=text, lang="en", slow=False)
                tts.save(audio_path)
                synthesized = True
            except Exception as e:
                print(f"Warning: gTTS failed: {e}. Falling back to offline synthesis...")

        # Play synthesized audio via Pygame if successful
        if synthesized:
            try:
                self._init_pygame_mixer()
                import pygame
                
                pygame.mixer.music.load(audio_path)
                pygame.mixer.music.play()
                
                # Setup VAD barge-in audio stream
                p_in = None
                stream_in = None
                if getattr(config, "VAD_BARGE_IN_THRESHOLD", 0) > 0 and not getattr(config, "TESTING", False):
                    try:
                        import pyaudio
                        p_in = pyaudio.PyAudio()
                        stream_in = p_in.open(
                            format=pyaudio.paInt16,
                            channels=1,
                            rate=16000,
                            input=True,
                            frames_per_buffer=512
                        )
                    except Exception as err:
                        print(f"Warning: VAD barge-in stream setup failed: {err}")
                        stream_in = None

                import struct
                import math

                # Block the worker thread until audio concludes
                while pygame.mixer.music.get_busy():
                    if self.interrupt_active:
                        pygame.mixer.music.stop()
                        break
                    
                    # Read mic input to check for barge-in threshold
                    if stream_in is not None:
                        try:
                            # Read small chunk in non-blocking/overflow-safe mode
                            data = stream_in.read(512, exception_on_overflow=False)
                            count = len(data) // 2
                            if count > 0:
                                shorts = struct.unpack(f"{count}h", data)
                                sum_squares = sum(s * s for s in shorts)
                                rms = math.sqrt(sum_squares / count)
                                if rms > config.VAD_BARGE_IN_THRESHOLD:
                                    print(f"VAD Barge-in triggered (RMS={rms:.1f} > threshold={config.VAD_BARGE_IN_THRESHOLD})")
                                    self.stop_speak()
                                    break
                        except Exception:
                            pass
                    
                    time.sleep(0.05)
                    
                # Clean up input stream if opened
                if stream_in is not None:
                    try:
                        stream_in.stop_stream()
                        stream_in.close()
                    except Exception:
                        pass
                if p_in is not None:
                    try:
                        p_in.terminate()
                    except Exception:
                        pass

                if hasattr(pygame.mixer.music, 'unload'):
                    try:
                        pygame.mixer.music.unload()
                    except Exception:
                        pass
                
                try:
                    os.remove(audio_path)
                except Exception:
                    pass
                return  # Success!
            except Exception as play_err:
                print(f"Warning: Pygame playback failed: {play_err}. Falling back to offline engine...")

        # Option C: Offline Fallback TTS (pyttsx3 / espeak)
        try:
            engine = self._get_offline_engine()
            engine.say(text)
            engine.runAndWait()
        except Exception as e:
            try:
                import subprocess
                # espeak is a native backup on linux
                subprocess.run(["espeak", text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                raise AudioPlaybackError(
                    f"Offline voice synthesis engine failed: {e}. "
                    "On Raspberry Pi, please make sure espeak is installed: 'sudo apt install espeak'"
                )
