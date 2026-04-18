from langdetect import detect, DetectorFactory
from langdetect.lang_detect_exception import LangDetectException
import httpx

DetectorFactory.seed = 42

OLLAMA_URL = "http://localhost:11434"
MODEL = "qwen2.5:7b"

LANG_NAMES = {
    "es": "Spanish", "en": "English", "fr": "French",
    "de": "German", "pt": "Portuguese", "it": "Italian",
    "zh-cn": "Chinese", "ja": "Japanese", "ko": "Korean",
    "ru": "Russian", "ar": "Arabic",
}

LANG_DISPLAY = {
    "es": "Español", "en": "English", "fr": "Français",
    "de": "Deutsch", "pt": "Português", "it": "Italiano",
    "zh-cn": "中文", "ja": "日本語", "ko": "한국어",
    "ru": "Русский", "ar": "العربية",
}

def call_ollama(prompt: str) -> str:
    with httpx.Client(timeout=120) as client:
        r = client.post(f"{OLLAMA_URL}/api/generate", json={
            "model": MODEL, "prompt": prompt,
            "stream": False, "options": {"temperature": 0.1}
        })
        return r.json().get("response", "").strip()

# Agente 1: Detector
def agent_detector(text: str) -> dict:
    try:
        code = detect(text)
        if code.startswith("zh"): code = "zh-cn"
        return {
            "agent": "detector", "icon": "🔍",
            "label": "Detector de idioma",
            "result": f"Idioma detectado: {LANG_DISPLAY.get(code, code)}",
            "code": code, "name": LANG_NAMES.get(code, code)
        }
    except LangDetectException:
        return {"agent": "detector", "icon": "🔍",
                "label": "Detector de idioma",
                "result": "Idioma detectado: English",
                "code": "en", "name": "English"}

# Agente 2: Terminólogo
def agent_terminology(text: str) -> dict:
    patterns = {
        "medical": ["diagnosis", "syndrome", "chronic", "therapy", "diagnóstico", "síndrome", "crónico"],
        "legal": ["jurisdiction", "liability", "clause", "jurisdicción", "responsabilidad"],
        "technical": ["algorithm", "API", "protocol", "algoritmo", "protocolo"],
        "financial": ["dividend", "equity", "portfolio", "dividendo", "patrimonio"],
    }
    text_lower = text.lower()
    found = {}
    for domain, terms in patterns.items():
        hits = [t for t in terms if t in text_lower]
        if hits: found[domain] = hits

    if found:
        primary = max(found, key=lambda d: len(found[d]))
        hint = f"This is {primary} domain text. Preserve technical terminology precisely."
        result = f"Dominio: {primary} — términos: {', '.join(found[primary][:4])}"
    else:
        hint = "General text. Use natural, fluent language."
        result = "Texto general, sin términos especializados"

    return {"agent": "terminologo", "icon": "📚",
            "label": "Terminólogo", "result": result, "hint": hint}

# Agente 3: Traductor
def agent_translator(text: str, source_lang: str, target_lang: str, hint: str) -> dict:
    prompt = f"""You are an expert professional translator.
Translate the following {source_lang} text into {target_lang}.
{hint}
Rules:
- Return ONLY the translated text, nothing else
- Preserve formatting and line breaks

Text:
{text}

Translation:"""
    translation = call_ollama(prompt)
    return {"agent": "traductor", "icon": "🌐",
            "label": "Traductor", "result": translation[:200],
            "translation": translation}

# Agente 4: Revisor
def agent_reviewer(original: str, translation: str, source_lang: str, target_lang: str) -> dict:
    ratio = len(translation) / max(len(original), 1)
    if translation.strip() == original.strip() or ratio < 0.15 or ratio > 6:
        return {"agent": "revisor", "icon": "✅",
                "label": "Revisor de calidad",
                "result": f"⚠️ Revisión básica — ratio: {ratio:.2f}",
                "final": translation}

    prompt = f"""You are a professional translation quality reviewer.
Review this translation and return an improved version if needed.
Return ONLY the final translation text, no comments.

Original ({source_lang}): {original}
Translation ({target_lang}): {translation}

Final translation:"""
    reviewed = call_ollama(prompt)
    rev_ratio = len(reviewed) / max(len(translation), 1)
    if rev_ratio < 0.3 or rev_ratio > 3:
        reviewed = translation

    return {"agent": "revisor", "icon": "✅",
            "label": "Revisor de calidad",
            "result": f"✅ Revisión completada — ratio: {ratio:.2f}",
            "final": reviewed}