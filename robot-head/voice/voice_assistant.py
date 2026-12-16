"""
RoboBuddy Voice Assistant
=========================

Pipeline:

Microphone
    ↓
Speech-to-Text
    ↓
RoboBuddy AI
    ↓
Verified Answer
    ↓
Neural Text-to-Speech
    ↓
Speaker
"""

import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from voice.speech_to_text import SpeechToText
from voice.text_to_speech import TextToSpeech
from ai.robobuddy_ai import RoboBuddyAI

try:
    from display.robot_display import RoboBuddyDisplay
except Exception as display_import_error:
    RoboBuddyDisplay = None
    print(f"[DISPLAY] Optional display module unavailable: {display_import_error}")


class VoiceAssistant:

    def __init__(self):

        print()
        print("=" * 70)
        print("ROBOBUDDY VOICE ASSISTANT")
        print("=" * 70)

        print()
        print("[SYSTEM] Initializing Speech-to-Text...")

        self.stt = SpeechToText()

        print()
        print("[SYSTEM] Initializing Neural Text-to-Speech...")

        self.tts = TextToSpeech(
            voice="en-IN-NeerjaNeural",
            rate="-5%",
            volume="+0%"
        )

        print()
        print("[SYSTEM] Initializing RoboBuddy AI...")

        self.ai = RoboBuddyAI()

        print()
        print("[SYSTEM] Initializing response display...")
        self.display = None
        if RoboBuddyDisplay is not None:
            try:
                self.display = RoboBuddyDisplay()
                print("[DISPLAY] Interactive response display initialized.")
            except Exception as display_error:
                print(f"[DISPLAY] Could not initialize display; voice mode will continue: {display_error}")

        print()
        print("[SYSTEM] All systems initialized.")
        print()

    # ---------------------------------------------------------
    # EXTRACT ANSWER
    # ---------------------------------------------------------

    def extract_answer(self, result):

        if result is None:

            return (
                "Sorry, I could not find a reliable answer "
                "for that question."
            )

        # Normal RoboBuddy dictionary result
        if isinstance(result, dict):

            answer = result.get(
                "answer"
            )

            if answer:

                return str(
                    answer
                ).strip()

            response = result.get(
                "response"
            )

            if response:

                return str(
                    response
                ).strip()

        # String result
        if isinstance(result, str):

            return result.strip()

        # Object fallback
        answer = getattr(
            result,
            "answer",
            None
        )

        if answer:

            return str(
                answer
            ).strip()

        return str(
            result
        ).strip()

    # ---------------------------------------------------------
    # EXIT COMMAND
    # ---------------------------------------------------------

    def is_exit_command(self, text):

        if not text:

            return False

        text = text.lower().strip()

        exit_commands = [

            "exit",
            "quit",
            "stop",
            "goodbye",
            "good bye",
            "shutdown",
            "close robobuddy",
            "turn off robobuddy"

        ]

        return text in exit_commands

    def speak_with_animation(self, message):
        """Synchronize the mouth with actual speaker playback."""
        def begin_animation():
            if self.display is not None:
                self.display.set_speaking(True)
        try:
            # This callback runs immediately after the audio player starts.
            self.tts.speak(message, on_playback_start=begin_animation)
        finally:
            if self.display is not None:
                self.display.set_speaking(False)

    # ---------------------------------------------------------
    # WELCOME
    # ---------------------------------------------------------

    def welcome(self):
        """Deliver the requested four-part ceremonial welcome at startup."""
        messages = [
            (
                "A very warm welcome to our Chairman, Thiru Justice P. Kalaiyarasan, "
                "Chairman of the P.T. Lee Chengalvaraya Naicker Trust and a former Judge "
                "of the High Court of Madras."
            ),
            (
                "We extend a warm welcome to our Director, Prof. Dr. M. Arularasu. "
                "His qualifications include B.E., M.E., Ph.D."
            ),
            (
                "A warm welcome to our Principal, Dr. P. Palanisamy, who holds M.E. "
                "and Ph.D. qualifications. We are pleased to welcome him."
            ),
            (
                "And a warm welcome to everyone from me, RoboBuddy. I am your AI guide "
                "for campus information and technical learning. I can help you find "
                "college information"
            ),
        ]

        print()
        print("=" * 70)
        print("ROBOBUDDY WELCOME")
        print("=" * 70)

        for index, message in enumerate(messages, start=1):
            print()
            print(f"[WELCOME {index}/4]")
            print(message)
            if self.display is not None:
                self.display.show_welcome(message)
            self.speak_with_animation(message)

    def process_question(self, question):

        print()
        print("-" * 70)
        print("USER:")
        print(question)
        print("-" * 70)

        if self.display is not None:
            self.display.show_question(question)
            self.display.show_thinking(question)

        try:

            print(
                "[AI] Processing question..."
            )

            result = self.ai.ask(
                question
            )

            if isinstance(result, dict):
                print(
                    "[AI] Decision:", result.get("decision", "UNKNOWN"),
                    "| Intent:", result.get("intent", "UNKNOWN"),
                    "| Confidence:", result.get("confidence", 0.0),
                    "| Source:", result.get("source", "not available")
                )

            answer = self.extract_answer(
                result
            )

            if not answer:

                answer = (
                    "Sorry, I do not have "
                    "a verified answer for that."
                )

            print()
            print("ROBOBUDDY:")
            print(answer)

            if self.display is not None:
                self.display.show_response(question, answer)

            print()
            print(
                "[VOICE] Speaking answer..."
            )

            if self.display is not None:
                self.display.set_status("Speaking the answer…")

            self.speak_with_animation(
                answer
            )

            if self.display is not None:
                self.display.show_response(question, answer)

            return answer

        except Exception as e:

            print()
            print(
                "[ERROR] AI processing error:"
            )

            print(e)

            error_message = (
                "Sorry, I am having trouble "
                "processing that question."
            )

            print(
                "ROBOBUDDY:",
                error_message
            )

            if self.display is not None:
                self.display.show_error(error_message)

            self.speak_with_animation(
                error_message
            )

            return error_message

    # ---------------------------------------------------------
    # MAIN LOOP
    # ---------------------------------------------------------

    def run(self):

        print()
        print("=" * 70)
        print("ROBOBUDDY IS READY")
        print("=" * 70)

        self.welcome()

        print()
        print(
            "Speak naturally."
        )

        print(
            "Say 'exit' or 'quit' to stop RoboBuddy."
        )

        print()

        while True:

            try:

                print()
                print(
                    "[LISTENING] RoboBuddy is listening..."
                )

                if self.display is not None:
                    self.display.show_listening()

                question = self.stt.listen()

                if not question:
                    print("[WARNING] No usable complete question detected.")
                    # If speech was recognized as a likely cut-off question, tell the
                    # user to repeat it. Do not speak on ordinary silence/timeouts.
                    if self.display is not None:
                        self.display.set_status("I did not get a clear question. Please try again.")
                    if getattr(self.stt, "last_error", None) == "incomplete":
                        retry_message = (
                            "I may not have heard your complete question. "
                            "Please repeat the full question, including the department name."
                        )
                        print("ROBOBUDDY:", retry_message)
                        self.speak_with_animation(retry_message)
                    continue

                question = str(
                    question
                ).strip()

                print(
                    "[STT] You said:",
                    question
                )

                if self.is_exit_command(
                    question
                ):

                    goodbye = (
                        "Goodbye. "
                        "It was nice talking with you. "
                        "Have a great day."
                    )

                    print()
                    print(
                        "ROBOBUDDY:",
                        goodbye
                    )

                    self.speak_with_animation(
                        goodbye
                    )
                    if self.display is not None:
                        self.display.show_response(question, goodbye)
                        self.display.set_status("Goodbye! RoboBuddy is shutting down.")

                    break

                self.process_question(
                    question
                )

                # Small delay before microphone opens again.
                # This prevents the microphone from accidentally
                # hearing the end of RoboBuddy's own speech.
                time.sleep(0.5)

            except KeyboardInterrupt:

                print()
                print(
                    "[SYSTEM] Keyboard interrupt received."
                )

                break

            except Exception as e:

                print()
                print(
                    "[SYSTEM ERROR]",
                    e
                )

                time.sleep(1)

        self.shutdown()

    # ---------------------------------------------------------
    # SHUTDOWN
    # ---------------------------------------------------------

    def shutdown(self):

        print()
        print(
            "[SYSTEM] Shutting down RoboBuddy..."
        )

        try:

            self.tts.shutdown()

        except Exception:

            pass

        try:
            if self.display is not None:
                self.display.close()
        except Exception:
            pass

        print(
            "[SYSTEM] RoboBuddy stopped."
        )


# =============================================================
# MAIN
# =============================================================

if __name__ == "__main__":

    assistant = VoiceAssistant()

    assistant.run()