from langdetect import detect, DetectorFactory
from langdetect.lang_detect_exception import LangDetectException
import httpx
import json

DetectorFactory.seed = 42

OLLAMA_URL = "http://localhost:11434"
MODEL = "qwen2.5:7b"

LANG_NAMES = {
    "es": "Spanish", "en": "English", "fr": "French",
    "de": "German", "pt": "Portuguese", "it": "Italian",
    "zh-cn": "Chinese", "ja": "Japanese", "ko": "Korean",
    "ru": "Russian", "ar": "Arabic", "nl": "Dutch",
}

def detect_language(text: str) -> dict:
    try:
        code = detect(text)
        if code.startswith("zh"):
            code = "zh-cn"
        return {"code": code, "name": LANG_NAMES.get(code, code)}
    except LangDetectException:
        return {"code": "en", "name": "English"}

def lookup_technical_terms(text: str) -> str:
    patterns = {
        "medical": ["diagnosis", "syndrome", "chronic", "therapy", "diagnóstico", "síndrome", "crónico", "terapia"],
        "legal": ["jurisdiction", "liability", "clause", "jurisdicción", "responsabilidad", "cláusula"],
        "technical": ["algorithm", "API", "latency", "protocol", "algoritmo", "protocolo"],
        "financial": ["dividend", "equity", "portfolio", "dividendo", "patrimonio", "cartera"],
    }
    text_lower = text.lower()
    found = []
    for domain, terms in patterns.items():
        hits = [t for t in terms if t in text_lower]
        if hits:
            found.append(f"{domain}: {', '.join(hits)}")
    if found:
        return f"Technical terms detected — {'; '.join(found)}. Preserve these carefully."
    return "No specialized technical terms. Standard translation applies."

def check_quality(original: str, translation: str) -> str:
    if not translation.strip():
        return "FAILED: translation is empty"
    if translation.strip() == original.strip():
        return "FAILED: translation identical to original"
    ratio = len(translation) / max(len(original), 1)
    if ratio < 0.2 or ratio > 5:
        return f"WARNING: unusual length ratio {ratio:.2f}"
    return f"PASSED: looks good (ratio: {ratio:.2f})"

def translate_with_ollama(text: str, source_lang: str, target_lang: str, hint: str) -> str:
    prompt = f"""You are an expert professional translator.
Translate the following {source_lang} text into {target_lang}.
{hint}

Rules:
- Return ONLY the translated text, nothing else
- Preserve formatting and line breaks
- Maintain the original tone

Text:
{text}

Translation:"""

    with httpx.Client(timeout=120) as client:
        response = client.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.1}
            }
        )
        return response.json().get("response", "").strip()

def run_agent(text: str, target_lang_code: str) -> list:
    """
    Ejecuta el agente y retorna lista de pasos con sus resultados.
    """
    steps = []
    target_lang = LANG_NAMES.get(target_lang_code, target_lang_code)

    # Paso 1: Detectar idioma
    det = detect_language(text)
    steps.append({
        "tool": "detect_language",
        "icon": "🔍",
        "label": "Detectando idioma",
        "input": text[:100],
        "result": f"Detected: {det['name']} (code: {det['code']})"
    })

    # Si origen == destino, no traducir
    if det["code"] == target_lang_code:
        steps.append({
            "tool": "same_language",
            "icon": "ℹ️",
            "label": "Sin traducción necesaria",
            "input": "",
            "result": "Origen y destino son el mismo idioma",
            "final": text
        })
        return steps

    # Paso 2: Buscar términos técnicos
    term_result = lookup_technical_terms(text)
    steps.append({
        "tool": "lookup_technical_terms",
        "icon": "📚",
        "label": "Analizando términos",
        "input": text[:100],
        "result": term_result
    })

    # Paso 3: Traducir
    translation = translate_with_ollama(text, det["name"], target_lang, term_result)
    steps.append({
        "tool": "translate_text",
        "icon": "🌐",
        "label": "Traduciendo",
        "input": f"{det['name']} → {target_lang}",
        "result": translation[:200]
    })

    # Paso 4: Verificar calidad
    quality = check_quality(text, translation)
    steps.append({
        "tool": "check_translation_quality",
        "icon": "✅",
        "label": "Verificando calidad",
        "input": "",
        "result": quality,
        "final": translation
    })

    return steps

def create_translator_agent():
    """Mantiene compatibilidad con main.py"""
    return None