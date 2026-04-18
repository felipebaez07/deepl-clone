from agents import (
    agent_detector, agent_terminology,
    agent_translator, agent_reviewer,
    LANG_NAMES
)
import json

def run_orchestrator(text: str, target_lang_code: str):
    target_lang = LANG_NAMES.get(target_lang_code, target_lang_code)

    yield f"data: {json.dumps({'type': 'orchestrator', 'message': 'Iniciando pipeline multi-agente...'})}\n\n"

    # Agente 1: Detector
    det = agent_detector(text)
    yield f"data: {json.dumps({'type': 'agent_done', 'agent': det['agent'], 'icon': det['icon'], 'label': det['label'], 'result': det['result']})}\n\n"

    if det["code"] == target_lang_code:
        yield f"data: {json.dumps({'type': 'final', 'translation': text})}\n\n"
        yield "data: [DONE]\n\n"
        return

    # Agente 2: Terminólogo
    term = agent_terminology(text)
    yield f"data: {json.dumps({'type': 'agent_done', 'agent': term['agent'], 'icon': term['icon'], 'label': term['label'], 'result': term['result']})}\n\n"

    # Agente 3: Traductor
    msg = f"Traduciendo {det['name']} hacia {target_lang}..."
    yield f"data: {json.dumps({'type': 'agent_start', 'agent': 'traductor', 'icon': '🌐', 'label': 'Traductor', 'message': msg})}\n\n"
    trans = agent_translator(text, det["name"], target_lang, term["hint"])
    yield f"data: {json.dumps({'type': 'agent_done', 'agent': trans['agent'], 'icon': trans['icon'], 'label': trans['label'], 'result': trans['result']})}\n\n"

    # Agente 4: Revisor
    yield f"data: {json.dumps({'type': 'agent_start', 'agent': 'revisor', 'icon': '✅', 'label': 'Revisor', 'message': 'Revisando calidad...'})}\n\n"
    rev = agent_reviewer(text, trans["translation"], det["name"], target_lang)
    yield f"data: {json.dumps({'type': 'agent_done', 'agent': rev['agent'], 'icon': rev['icon'], 'label': rev['label'], 'result': rev['result']})}\n\n"

    yield f"data: {json.dumps({'type': 'final', 'translation': rev['final']})}\n\n"
    yield "data: [DONE]\n\n"