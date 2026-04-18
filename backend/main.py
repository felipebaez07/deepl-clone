from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from langdetect import detect, DetectorFactory
from langdetect.lang_detect_exception import LangDetectException
import httpx
import json

DetectorFactory.seed = 42

app = FastAPI(title="DeepL Clone API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

OLLAMA_URL = "http://localhost:11434"
MODEL = "qwen2.5:7b"

LANGUAGES = {
    "es": "Español",
    "en": "English",
    "fr": "Français",
    "de": "Deutsch",
    "pt": "Português",
    "it": "Italiano",
    "zh-cn": "中文",
    "ja": "日本語",
    "ko": "한국어",
    "ru": "Русский",
}

LANG_NAMES_EN = {
    "es": "Spanish",
    "en": "English",
    "fr": "French",
    "de": "German",
    "pt": "Portuguese",
    "it": "Italian",
    "zh-cn": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
    "ru": "Russian",
}

class TranslateRequest(BaseModel):
    text: str
    source_lang: str = "auto"
    target_lang: str = "en"

def detect_language(text: str) -> str:
    try:
        detected = detect(text)
        if detected.startswith("zh"):
            return "zh-cn"
        return detected if detected in LANG_NAMES_EN else "en"
    except LangDetectException:
        return "en"

def build_prompt(text: str, source_lang: str, target_lang: str) -> str:
    src_name = LANG_NAMES_EN.get(source_lang, source_lang)
    tgt_name = LANG_NAMES_EN.get(target_lang, target_lang)
    return f"""You are an expert professional translator.
Translate the following {src_name} text into {tgt_name}.

Rules:
- Return ONLY the translated text. No explanations, no notes, no quotes.
- Preserve all formatting, line breaks, and punctuation exactly.
- Maintain the tone and register of the original.
- Keep proper nouns and brand names unless a standard translation exists.

Text:
{text}

Translation:"""

@app.post("/translate")
async def translate(req: TranslateRequest):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Texto vacío")

    actual_source = req.source_lang
    if req.source_lang == "auto":
        actual_source = detect_language(req.text)

    if actual_source == req.target_lang:
        async def same_lang():
            yield f"data: {json.dumps({'detected_lang': actual_source})}\n\n"
            yield f"data: {json.dumps({'token': req.text})}\n\n"
            yield "data: [DONE]\n\n"
        return StreamingResponse(same_lang(), media_type="text/event-stream")

    prompt = build_prompt(req.text, actual_source, req.target_lang)

    async def stream():
        yield f"data: {json.dumps({'detected_lang': actual_source})}\n\n"
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream(
                "POST",
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": MODEL,
                    "prompt": prompt,
                    "stream": True,
                    "options": {
                        "temperature": 0.1,
                        "top_p": 0.9,
                    }
                }
            ) as resp:
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        token = data.get("response", "")
                        if token:
                            yield f"data: {json.dumps({'token': token})}\n\n"
                        if data.get("done"):
                            yield "data: [DONE]\n\n"
                    except json.JSONDecodeError:
                        continue

    return StreamingResponse(stream(), media_type="text/event-stream")

@app.get("/languages")
def get_languages():
    return LANGUAGES

@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL}

## ── MONO-AGENTE ──────────────────────────────────────────
from agent import run_agent
import asyncio

TOOL_ICONS = {
    "detect_language": "🔍",
    "lookup_technical_terms": "📚",
    "translate_text": "🌐",
    "check_translation_quality": "✅",
}

class AgentTranslateRequest(BaseModel):
    text: str
    target_lang: str = "en"

@app.post("/agent/translate")
async def agent_translate(req: AgentTranslateRequest):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Texto vacío")

    async def stream():
        try:
            yield f"data: {json.dumps({'type': 'start', 'message': 'Agente iniciado...'})}\n\n"

            loop = asyncio.get_event_loop()
            steps = await loop.run_in_executor(
                None,
                lambda: run_agent(req.text, req.target_lang)
            )

            final_translation = ""
            for i, step in enumerate(steps):
                yield f"data: {json.dumps({'type': 'action', 'step': i+1, 'tool': step['tool'], 'icon': step['icon'], 'input': step['input']})}\n\n"
                await asyncio.sleep(0.1)
                yield f"data: {json.dumps({'type': 'observation', 'step': i+1, 'tool': step['tool'], 'result': step['result']})}\n\n"
                await asyncio.sleep(0.1)
                if "final" in step:
                    final_translation = step["final"]

            yield f"data: {json.dumps({'type': 'final', 'translation': final_translation})}\n\n"
            yield "data: [DONE]\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
# ── MULTI-AGENTE ──────────────────────────────────────────
from orchestrator import run_orchestrator

class MultiAgentRequest(BaseModel):
    text: str
    target_lang: str = "en"

@app.post("/multiagent/translate")
async def multiagent_translate(req: MultiAgentRequest):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Texto vacío")

    async def stream():
        try:
            loop = asyncio.get_event_loop()
            queue = asyncio.Queue()

            def run():
                for event in run_orchestrator(req.text, req.target_lang):
                    queue.put_nowait(event)
                queue.put_nowait(None)

            await loop.run_in_executor(None, run)

            while True:
                item = await queue.get()
                if item is None:
                    break
                yield item

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")