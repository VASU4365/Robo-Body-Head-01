"""Cute, expressive RoboBuddy face drawn with Tkinter Canvas primitives.

No image assets or extra packages are required. ``mouth_open`` is toggled by
RoboBuddyDisplay while TTS is speaking to create a simple talking animation.
"""


PALETTE = {
    "ink": "#17324d",
    "shell": "#dff7ff",
    "shell_edge": "#63c9e8",
    "inner": "#f8fdff",
    "blue": "#48bfe3",
    "deep_blue": "#219ebc",
    "cheek": "#ffb5c2",
    "mouth": "#26364b",
    "tongue": "#ff7b9c",
    "sparkle": "#ffffff",
    "happy_light": "#b7f7d4",
    "warning": "#ffbf69",
}


def draw_face(canvas, emotion="neutral", blink=False, mouth_open=False):
    """Draw a friendly kawaii robot face with distinct expressions."""
    canvas.delete("face")
    w = max(canvas.winfo_width(), 240)
    h = max(canvas.winfo_height(), 260)
    cx, cy = w / 2, h / 2 + 3
    tag = "face"
    p = PALETTE

    # Antenna with a small shiny sensor.
    canvas.create_line(cx, cy - 103, cx, cy - 124, fill=p["deep_blue"], width=7,
                       capstyle="round", tags=tag)
    canvas.create_oval(cx - 13, cy - 145, cx + 13, cy - 119,
                       fill=p["blue"], outline=p["deep_blue"], width=2, tags=tag)
    canvas.create_oval(cx - 7, cy - 140, cx - 1, cy - 134,
                       fill=p["sparkle"], outline="", tags=tag)

    # Side ear modules and small screws.
    canvas.create_oval(cx - 111, cy - 42, cx - 82, cy + 24,
                       fill=p["blue"], outline=p["deep_blue"], width=2, tags=tag)
    canvas.create_oval(cx + 82, cy - 42, cx + 111, cy + 24,
                       fill=p["blue"], outline=p["deep_blue"], width=2, tags=tag)
    for x in (cx - 97, cx + 97):
        canvas.create_oval(x - 3, cy - 9, x + 3, cy - 3,
                           fill=p["sparkle"], outline="", tags=tag)

    # Soft, rounded head shell (layered ovals make it feel less box-like).
    canvas.create_oval(cx - 101, cy - 111, cx + 101, cy + 91,
                       fill=p["shell_edge"], outline=p["deep_blue"], width=3, tags=tag)
    canvas.create_oval(cx - 94, cy - 105, cx + 94, cy + 83,
                       fill=p["shell"], outline="", tags=tag)
    canvas.create_oval(cx - 76, cy - 91, cx - 26, cy - 80,
                       fill="#ffffff", outline="", tags=tag)

    # Eye positions are deliberately wide apart for a cute, friendly look.
    eye_y = cy - 28
    left_eye = cx - 42
    right_eye = cx + 42

    if blink:
        for ex in (left_eye, right_eye):
            canvas.create_arc(ex - 18, eye_y - 7, ex + 18, eye_y + 12,
                              start=15, extent=150, style="arc", outline=p["ink"],
                              width=5, tags=tag)
    elif emotion in ("happy", "excited", "waving", "grateful"):
        # Smiling crescent eyes.
        for ex in (left_eye, right_eye):
            canvas.create_arc(ex - 17, eye_y - 9, ex + 17, eye_y + 17,
                              start=15, extent=150, style="arc", outline=p["ink"],
                              width=5, tags=tag)
            canvas.create_oval(ex - 3, eye_y - 3, ex + 2, eye_y + 2,
                               fill=p["sparkle"], outline="", tags=tag)
    else:
        eye_radius = 17 if emotion in ("curious", "surprised", "confused") else 15
        for ex in (left_eye, right_eye):
            canvas.create_oval(ex - eye_radius, eye_y - eye_radius,
                               ex + eye_radius, eye_y + eye_radius,
                               fill=p["inner"], outline=p["ink"], width=2, tags=tag)
            # Pupils look forward; highlights add the signature cute expression.
            pupil_shift = -2 if emotion == "thinking" else 1
            canvas.create_oval(ex - 8 + pupil_shift, eye_y - 9,
                               ex + 8 + pupil_shift, eye_y + 9,
                               fill=p["ink"], outline="", tags=tag)
            canvas.create_oval(ex - 4 + pupil_shift, eye_y - 7,
                               ex + 1 + pupil_shift, eye_y - 2,
                               fill=p["sparkle"], outline="", tags=tag)
            canvas.create_oval(ex + 4 + pupil_shift, eye_y + 2,
                               ex + 7 + pupil_shift, eye_y + 5,
                               fill=p["sparkle"], outline="", tags=tag)

    # Brows make the expressions easy to distinguish.
    brow_y = eye_y - 25
    if emotion in ("curious", "surprised"):
        canvas.create_line(left_eye - 15, brow_y - 1, left_eye + 12, brow_y - 6,
                           fill=p["ink"], width=4, capstyle="round", tags=tag)
        canvas.create_line(right_eye - 12, brow_y - 6, right_eye + 15, brow_y - 1,
                           fill=p["ink"], width=4, capstyle="round", tags=tag)
    elif emotion in ("confused", "concerned"):
        canvas.create_line(left_eye - 16, brow_y - 5, left_eye + 10, brow_y + 2,
                           fill=p["ink"], width=4, capstyle="round", tags=tag)
        canvas.create_line(right_eye - 10, brow_y + 2, right_eye + 16, brow_y - 5,
                           fill=p["ink"], width=4, capstyle="round", tags=tag)
    elif emotion == "thinking":
        canvas.create_line(left_eye - 13, brow_y, left_eye + 12, brow_y - 3,
                           fill=p["ink"], width=4, capstyle="round", tags=tag)
        canvas.create_line(right_eye - 12, brow_y - 7, right_eye + 13, brow_y - 7,
                           fill=p["ink"], width=4, capstyle="round", tags=tag)

    # Rosy cheeks are a consistent character feature.
    canvas.create_oval(cx - 76, cy + 3, cx - 53, cy + 17,
                       fill=p["cheek"], outline="", tags=tag)
    canvas.create_oval(cx + 53, cy + 3, cx + 76, cy + 17,
                       fill=p["cheek"], outline="", tags=tag)

    # Mouth: while TTS is active the UI toggles mouth_open to mimic speech.
    mouth_cx, mouth_y = cx, cy + 34
    if mouth_open:
        if emotion in ("happy", "excited", "waving", "grateful"):
            canvas.create_oval(mouth_cx - 20, mouth_y - 5, mouth_cx + 20, mouth_y + 24,
                               fill=p["mouth"], outline=p["ink"], width=2, tags=tag)
            canvas.create_arc(mouth_cx - 13, mouth_y + 8, mouth_cx + 13, mouth_y + 21,
                              start=180, extent=180, style="pieslice", fill=p["tongue"],
                              outline="", tags=tag)
        else:
            canvas.create_oval(mouth_cx - 15, mouth_y - 6, mouth_cx + 15, mouth_y + 20,
                               fill=p["mouth"], outline=p["ink"], width=2, tags=tag)
    elif emotion in ("happy", "excited", "waving", "grateful"):
        canvas.create_arc(mouth_cx - 32, mouth_y - 18, mouth_cx + 32, mouth_y + 24,
                          start=205, extent=130, style="arc", outline=p["ink"],
                          width=5, tags=tag)
    elif emotion == "concerned":
        canvas.create_arc(mouth_cx - 25, mouth_y + 1, mouth_cx + 25, mouth_y + 26,
                          start=20, extent=140, style="arc", outline=p["ink"],
                          width=4, tags=tag)
    elif emotion == "confused":
        canvas.create_line(mouth_cx - 23, mouth_y + 7, mouth_cx + 23, mouth_y + 1,
                           fill=p["ink"], width=4, capstyle="round", tags=tag)
    elif emotion == "surprised":
        canvas.create_oval(mouth_cx - 10, mouth_y - 3, mouth_cx + 10, mouth_y + 18,
                           fill=p["mouth"], outline=p["ink"], width=2, tags=tag)
    else:
        canvas.create_arc(mouth_cx - 24, mouth_y - 5, mouth_cx + 24, mouth_y + 20,
                          start=205, extent=130, style="arc", outline=p["ink"],
                          width=4, tags=tag)

    # Tiny neck and chest status light complete the mascot.
    canvas.create_rectangle(cx - 17, cy + 80, cx + 17, cy + 99,
                            fill=p["blue"], outline=p["deep_blue"], width=2, tags=tag)
    canvas.create_oval(cx - 10, cy + 87, cx + 10, cy + 107,
                       fill=p["happy_light"] if emotion not in ("confused", "concerned") else p["warning"],
                       outline=p["deep_blue"], width=1, tags=tag)

    # Small floating sparkles for the cheerful mascot.
    if emotion in ("happy", "excited", "waving", "grateful"):
        for sx, sy in ((cx - 83, cy - 68), (cx + 81, cy - 71)):
            canvas.create_line(sx - 5, sy, sx + 5, sy, fill=p["blue"], width=2, tags=tag)
            canvas.create_line(sx, sy - 5, sx, sy + 5, fill=p["blue"], width=2, tags=tag)

    # Scale the mascot to use the available canvas area. On the wide display this
    # makes RoboBuddy the main visual focus rather than a small icon.
    scale = min((w - 24) / 230, (h - 24) / 290)
    scale = max(0.85, min(scale, 3.0))
    if abs(scale - 1.0) > 0.03 and hasattr(canvas, "scale"):
        canvas.scale(tag, cx, cy, scale, scale)

