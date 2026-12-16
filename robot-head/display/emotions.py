"""Simple, context-aware facial-expression selection for RoboBuddy.

These rules choose UI expressions from conversation text. They do not infer a
person's real emotional state and do not require an LLM.
"""

import re


def emotion_for_question(question: str) -> str:
    text = (question or "").lower().strip()
    if not text:
        return "neutral"
    if re.search(r"\b(thank you|thanks|grateful|appreciate it)\b", text):
        return "grateful"
    if re.search(r"\b(bye|goodbye|see you|exit|quit)\b", text):
        return "waving"
    if re.search(r"\b(wow|awesome|amazing|fantastic|let's go|lets go)\b", text):
        return "excited"
    if re.search(r"\b(hello|hi|hey|good morning|good afternoon|good evening|how are you)\b", text):
        return "happy"
    if re.search(r"\b(sorry|sad|upset|problem|failed|error|not working)\b", text):
        return "concerned"
    if re.search(r"\b(why|how|explain|difference|compare|calculate|solve|algorithm|model|machine learning|deep learning|python|program)\b", text):
        return "thinking"
    if re.search(r"\b(college|course|department|hod|admission|hostel|library|principal|director|chairman|exam|fee|placement|campus)\b", text):
        return "curious"
    if re.search(r"\b(surprise|surprising|really\?|is that true|seriously)\b", text):
        return "surprised"
    if text.endswith("?") or re.match(r"^(who|what|when|where|which|whose|is|are|can|could|do|does|did|will|would)\b", text):
        return "curious"
    return "attentive"


def emotion_for_answer(question: str, answer: str) -> str:
    q = (question or "").lower()
    a = (answer or "").lower()
    if any(p in q for p in ("goodbye", "see you", "exit", "quit")):
        return "waving"
    if any(p in q for p in ("thank you", "thanks", "appreciate it")):
        return "grateful"
    if any(p in a for p in (
        "could not find", "don't have a verified", "do not have a verified",
        "please clarify", "repeat the full question", "i couldn't understand"
    )):
        return "confused"
    if any(p in q for p in ("wow", "awesome", "amazing", "fantastic")):
        return "excited"
    if any(p in q for p in ("hello", "hi robobuddy", "how are you")):
        return "happy"
    if any(p in q for p in (
        "explain", "difference", "why", "how does", "how do", "algorithm",
        "deep learning", "machine learning", "calculate", "solve"
    )):
        return "thinking"
    if any(p in q for p in (
        "college", "course", "department", "hod", "admission", "hostel",
        "principal", "director", "chairman", "exam", "placement"
    )):
        return "happy"
    return "attentive"
