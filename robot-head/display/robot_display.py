"""Tkinter response display with a question-aware animated RoboBuddy face.

The UI is optional: if Tkinter cannot open a window (for example, on a
headless system), the voice assistant continues to work without it.
"""

from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

from display.face import draw_face
from display.emotions import emotion_for_question, emotion_for_answer


class RoboBuddyDisplay:
    def __init__(self, title="RoboBuddy AI | Interactive Display"):
        self.title = title
        self._events = queue.Queue()
        self._ready = threading.Event()
        self._closed = False
        self._root = None
        self._face = None
        self._status = None
        self._emotion_label = None
        self._question_text = None
        self._answer_text = None
        self._history = None
        self._emotion = "happy"
        self._blink = False
        self._speaking = False
        self._mouth_open = False
        self._thread = threading.Thread(target=self._ui_thread, name="RoboBuddyDisplay", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=4)

    def _ui_thread(self):
        try:
            root = tk.Tk()
            self._root = root
            root.title(self.title)
            root.geometry("1440x900")
            root.minsize(1000, 650)
            root.configure(bg="#06152e")
            root.protocol("WM_DELETE_WINDOW", self._on_close)

            style = ttk.Style(root)
            try:
                style.theme_use("clam")
            except tk.TclError:
                pass
            style.configure("TFrame", background="#071a38")

            header = tk.Frame(root, bg="#071a38", height=74)
            header.pack(fill="x", padx=16, pady=(14, 8))
            header.pack_propagate(False)
            tk.Label(header, text="🎓 RoboBuddy", bg="#071a38", fg="#f2f8ff",
                     font=("Segoe UI", 25, "bold")).pack(side="left", padx=18, pady=12)
            tk.Label(header, text="YOUR COLLEGE AI ASSISTANT", bg="#071a38", fg="#56cfff",
                     font=("Segoe UI", 11, "bold")).pack(side="right", padx=22)

            # Layout target: about 70% of the screen for the mascot, 10% for
            # the question and 20% for the response (question + answer = 30%).
            content = tk.Frame(root, bg="#06152e")
            content.pack(fill="both", expand=True, padx=16, pady=(0, 12))
            content.grid_rowconfigure(0, weight=1)
            content.grid_columnconfigure(0, weight=7, uniform="screen")
            content.grid_columnconfigure(1, weight=3, uniform="screen")

            face_panel = tk.Frame(content, bg="#071d40", highlightbackground="#1764a5", highlightthickness=2)
            face_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
            tk.Label(face_panel, text="Ask • Learn • Grow Together", bg="#071d40", fg="#8bcfff",
                     font=("Segoe UI", 15, "italic")).pack(pady=(12, 0))
            self._face = tk.Canvas(face_panel, bg="#071d40", highlightthickness=0)
            self._face.pack(fill="both", expand=True, padx=8, pady=4)
            self._face.bind("<Configure>", lambda _event: self._render_face())
            self._emotion_label = tk.Label(face_panel, text="HAPPY", bg="#092750", fg="#63e5ff",
                                           font=("Segoe UI", 13, "bold"), pady=8)
            self._emotion_label.pack(fill="x", padx=18, pady=(0, 8))
            self._status = tk.Label(face_panel, text="Starting up…", bg="#0b315c", fg="#effaff",
                                    font=("Segoe UI", 11, "bold"), wraplength=620, padx=12, pady=10)
            self._status.pack(fill="x", padx=18, pady=(0, 14))

            right = tk.Frame(content, bg="#06152e")
            right.grid(row=0, column=1, sticky="nsew")
            right.grid_rowconfigure(0, weight=1)  # question: roughly 1/3 of right = 10% overall
            right.grid_rowconfigure(1, weight=2)  # answer: roughly 2/3 of right = 20% overall
            right.grid_columnconfigure(0, weight=1)

            qpanel = tk.Frame(right, bg="#0a2a54", highlightbackground="#1688e8", highlightthickness=2)
            qpanel.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
            tk.Label(qpanel, text="🎙  YOUR QUESTION", bg="#0a2a54", fg="#71d7ff",
                     font=("Segoe UI", 12, "bold"), anchor="w").pack(fill="x", padx=14, pady=(12, 5))
            self._question_text = tk.Text(qpanel, height=4, wrap="word", bg="#0d3568", fg="#ffffff",
                                          insertbackground="white", relief="flat", padx=12, pady=10,
                                          font=("Segoe UI", 12), bd=0)
            self._question_text.pack(fill="both", expand=True, padx=12, pady=(0, 12))
            self._question_text.configure(state="disabled")

            apanel = tk.Frame(right, bg="#08234a", highlightbackground="#0877d8", highlightthickness=2)
            apanel.grid(row=1, column=0, sticky="nsew")
            tk.Label(apanel, text="🤖 ROBOBUDDY'S RESPONSE", bg="#08234a", fg="#71d7ff",
                     font=("Segoe UI", 12, "bold"), anchor="w").pack(fill="x", padx=14, pady=(12, 5))
            self._answer_text = ScrolledText(apanel, wrap="word", bg="#061b3a", fg="#e8f4ff",
                                             relief="flat", padx=13, pady=12, font=("Segoe UI", 11),
                                             insertbackground="white", bd=0)
            self._answer_text.pack(fill="both", expand=True, padx=12, pady=(0, 12))
            self._answer_text.configure(state="disabled")

            self._footer = tk.Label(root, text="Listening  •  Thinking  •  Speaking  |  RoboBuddy — Always Here For You",
                                    bg="#041126", fg="#8bcfff", anchor="center", padx=16, pady=10,
                                    font=("Segoe UI", 10, "bold"))
            self._footer.pack(fill="x", side="bottom")

            self._set_text(self._question_text, "Welcome! Ask me a question.")
            self._set_text(self._answer_text, "Hello! I am RoboBuddy, your college AI assistant. I can answer questions from my college and technical knowledge datasets.")
            self._render_face()
            self._ready.set()
            root.after(50, self._poll_events)
            root.after(2400, self._blink_once)
            root.after(110, self._animate_mouth)
            root.mainloop()
        except Exception as exc:
            print(f"[DISPLAY] Display window unavailable; continuing without display: {exc}")
            self._ready.set()

    @staticmethod
    def _set_text(widget, text):
        if widget is None:
            return
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", str(text))
        widget.configure(state="disabled")

    def _render_face(self):
        if self._face is not None:
            draw_face(self._face, self._emotion, self._blink, self._mouth_open)
            if self._emotion_label is not None:
                self._emotion_label.configure(text=self._emotion.replace("_", " ").upper())

    def _blink_once(self):
        if self._closed or self._root is None:
            return
        self._blink = True
        self._render_face()
        self._root.after(160, self._unblink)
        self._root.after(2600, self._blink_once)

    def _unblink(self):
        self._blink = False
        self._render_face()

    def _animate_mouth(self):
        """Animate the mouth while the text-to-speech engine is speaking."""
        if self._closed or self._root is None:
            return
        if self._speaking:
            self._mouth_open = not self._mouth_open
            self._render_face()
        elif self._mouth_open:
            self._mouth_open = False
            self._render_face()
        self._root.after(115 if self._speaking else 180, self._animate_mouth)

    def _on_close(self):
        self._closed = True
        try:
            self._root.destroy()
        except Exception:
            pass

    def _poll_events(self):
        if self._closed or self._root is None:
            return
        try:
            while True:
                name, payload = self._events.get_nowait()
                if name == "status":
                    self._status.configure(text=payload)
                    self._footer.configure(text=payload)
                elif name == "question":
                    self._set_text(self._question_text, payload)
                elif name == "answer":
                    self._set_text(self._answer_text, payload)
                elif name == "emotion":
                    self._emotion = payload
                    self._render_face()
                elif name == "speaking":
                    self._speaking = bool(payload)
                    if not self._speaking:
                        self._mouth_open = False
                    self._render_face()
                elif name == "welcome":
                    self._set_text(self._answer_text, payload)
                    self._emotion = "happy"
                    self._render_face()
        except queue.Empty:
            pass
        self._root.after(80, self._poll_events)

    def _send(self, event, payload):
        if not self._closed:
            self._events.put((event, payload))

    def set_status(self, message):
        self._send("status", message)

    def set_speaking(self, active):
        self._send("speaking", bool(active))
        if active:
            self.set_status("Speaking…")

    def show_welcome(self, message):
        self._send("welcome", message)
        self._send("status", "Welcome! Ready to listen.")

    def show_listening(self):
        self.set_status("Listening to your question…")
        self._send("emotion", "attentive")

    def show_question(self, question):
        self._send("question", question)
        self._send("emotion", emotion_for_question(question))
        self.set_status("Question received. Thinking about the best answer…")

    def show_thinking(self, question=None):
        if question:
            self._send("question", question)
        self._send("emotion", "thinking")
        self.set_status("Thinking… searching the college and technical knowledge datasets.")

    def show_response(self, question, answer):
        self._send("question", question)
        self._send("answer", answer)
        self._send("emotion", emotion_for_answer(question, answer))
        self.set_status("Response ready. Ask another question whenever you are ready.")

    def show_error(self, message):
        self._send("answer", message)
        self._send("emotion", "concerned")
        self.set_status("I had trouble processing that request.")

    def close(self):
        self._closed = True
        if self._root is not None:
            try:
                self._events.put(("status", "RoboBuddy is shutting down…"))
                self._root.after(0, self._root.destroy)
            except Exception:
                pass
