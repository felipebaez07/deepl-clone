import { useState } from "react"
import "./App.css"

const LANGUAGES = {
  es: "Español", en: "English", fr: "Français", de: "Deutsch",
  pt: "Português", it: "Italiano", "zh-cn": "中文", ja: "日本語",
  ko: "한국어", ru: "Русский",
}

const LANG_LABELS = {
  es: "ES", en: "EN", fr: "FR", de: "DE", pt: "PT",
  it: "IT", "zh-cn": "ZH", ja: "JA", ko: "KO", ru: "RU",
}

const TOOL_INFO = {
  detect_language:           { icon: "🔍", label: "Detectando idioma" },
  lookup_technical_terms:    { icon: "📚", label: "Analizando términos" },
  translate_text:            { icon: "🌐", label: "Traduciendo" },
  check_translation_quality: { icon: "✅", label: "Verificando calidad" },
}

export default function App() {
  const [sourceText, setSourceText]     = useState("")
  const [targetText, setTargetText]     = useState("")
  const [sourceLang, setSourceLang]     = useState("auto")
  const [targetLang, setTargetLang]     = useState("en")
  const [detectedLang, setDetectedLang] = useState(null)
  const [loading, setLoading]           = useState(false)
  const [charCount, setCharCount]       = useState(0)
  const [mode, setMode]                 = useState("pipeline")
  const [agentSteps, setAgentSteps]     = useState([])
  const [agentStatus, setAgentStatus]   = useState("")

  const handleSourceChange = (e) => {
    setSourceText(e.target.value)
    setCharCount(e.target.value.length)
  }

  const handleSwap = () => {
    if (sourceLang === "auto") return
    setSourceText(targetText)
    setTargetText(sourceText)
    setSourceLang(targetLang)
    setTargetLang(sourceLang)
    setCharCount(targetText.length)
  }

  const handleClear = () => {
    setSourceText("")
    setTargetText("")
    setDetectedLang(null)
    setCharCount(0)
    setAgentSteps([])
    setAgentStatus("")
  }

  const translatePipeline = async () => {
    setLoading(true)
    setTargetText("")
    setDetectedLang(null)
    try {
      const res = await fetch("http://localhost:8000/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: sourceText, source_lang: sourceLang, target_lang: targetLang }),
      })
      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ""
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split("\n")
        buffer = lines.pop()
        for (const line of lines) {
          if (line.startsWith("data: ")) {
            const payload = line.slice(6)
            if (payload === "[DONE]") { setLoading(false); return }
            const data = JSON.parse(payload)
            if (data.detected_lang) setDetectedLang(data.detected_lang)
            if (data.token) setTargetText((prev) => prev + data.token)
          }
        }
      }
    } catch {
      setTargetText("Error conectando con el backend.")
    } finally {
      setLoading(false)
    }
  }

  const translateAgent = async () => {
    setLoading(true)
    setTargetText("")
    setAgentSteps([])
    setAgentStatus("Iniciando agente...")
    try {
      const res = await fetch("http://localhost:8000/agent/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: sourceText, target_lang: targetLang }),
      })
      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ""
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split("\n")
        buffer = lines.pop()
        for (const line of lines) {
          if (line.startsWith("data: ")) {
            const payload = line.slice(6)
            if (payload === "[DONE]") { setLoading(false); return }
            const data = JSON.parse(payload)
            if (data.type === "start") setAgentStatus(data.message)
            if (data.type === "action") {
              const info = TOOL_INFO[data.tool] || { icon: "⚙️", label: data.tool }
              setAgentStatus(`${info.icon} ${info.label}...`)
              setAgentSteps((prev) => [...prev, {
                tool: data.tool, icon: info.icon,
                label: info.label, input: data.input, step: data.step
              }])
            }
            if (data.type === "observation") {
              setAgentSteps((prev) => prev.map((s) =>
                s.step === data.step ? { ...s, result: data.result } : s
              ))
            }
            if (data.type === "final") {
              setTargetText(data.translation)
              setAgentStatus("✅ Completado")
            }
            if (data.type === "error") {
              setTargetText("Error: " + data.message)
              setAgentStatus("❌ Error")
            }
          }
        }
      }
    } catch {
      setTargetText("Error conectando con el backend.")
      setAgentStatus("❌ Error de conexión")
    } finally {
      setLoading(false)
    }
  }

  const translateMultiAgent = async () => {
    setLoading(true)
    setTargetText("")
    setAgentSteps([])
    setAgentStatus("Iniciando multi-agente...")
    try {
      const res = await fetch("http://localhost:8000/multiagent/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: sourceText, target_lang: targetLang }),
      })
      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ""
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split("\n")
        buffer = lines.pop()
        for (const line of lines) {
          if (line.startsWith("data: ")) {
            const payload = line.slice(6)
            if (payload === "[DONE]") { setLoading(false); return }
            const data = JSON.parse(payload)
            if (data.type === "orchestrator") setAgentStatus(data.message)
            if (data.type === "agent_start") setAgentStatus(`${data.icon} ${data.message}`)
            if (data.type === "agent_done") {
              setAgentStatus(`${data.icon} ${data.label} completado`)
              setAgentSteps((prev) => [...prev, {
                tool: data.agent, icon: data.icon,
                label: data.label, result: data.result,
                step: prev.length + 1
              }])
            }
            if (data.type === "final") {
              setTargetText(data.translation)
              setAgentStatus("✅ Completado")
            }
            if (data.type === "error") {
              setTargetText("Error: " + data.message)
              setAgentStatus("❌ Error")
            }
          }
        }
      }
    } catch {
      setTargetText("Error conectando con el backend.")
      setAgentStatus("❌ Error de conexión")
    } finally {
      setLoading(false)
    }
  }

  const handleTranslate = () => {
    if (!sourceText.trim()) return
    if (mode === "pipeline") translatePipeline()
    else if (mode === "agent") translateAgent()
    else translateMultiAgent()
  }

  const btnLabel = () => {
    if (loading) return <span className="spinner" />
    if (mode === "agent") return "Ejecutar agente →"
    if (mode === "multiagent") return "Ejecutar multi-agente →"
    return "Traducir →"
  }

  return (
    <div className="app">
      <header className="header">
        <div className="logo">
          <span className="logo-deep">Deep</span>
          <span className="logo-llm">LLM</span>
        </div>
        <p className="tagline">Traducción potenciada por IA local · Ollama + Qwen 2.5</p>
        <div className="mode-switcher">
          <button className={`mode-btn ${mode === "pipeline" ? "active" : ""}`} onClick={() => setMode("pipeline")}>
            ⚡ Pipeline
          </button>
          <button className={`mode-btn ${mode === "agent" ? "active" : ""}`} onClick={() => setMode("agent")}>
            🤖 Mono-agente
          </button>
          <button className={`mode-btn ${mode === "multiagent" ? "active" : ""}`} onClick={() => setMode("multiagent")}>
            🔀 Multi-agente
          </button>
        </div>
      </header>

      <main className="translator">
        <div className="panel panel-source">
          <div className="panel-header">
            <div className="lang-tabs">
              <button className={`lang-tab ${sourceLang === "auto" ? "active" : ""}`} onClick={() => setSourceLang("auto")}>
                Detectar
                {detectedLang && sourceLang === "auto" && (
                  <span className="detected-badge">{LANG_LABELS[detectedLang] || detectedLang.toUpperCase()}</span>
                )}
              </button>
              {["es", "en", "fr", "de", "pt"].map((lang) => (
                <button key={lang} className={`lang-tab ${sourceLang === lang ? "active" : ""}`} onClick={() => setSourceLang(lang)}>
                  {LANG_LABELS[lang]}
                </button>
              ))}
            </div>
          </div>
          <textarea className="text-area" placeholder="Escribe o pega el texto aquí..."
            value={sourceText} onChange={handleSourceChange} maxLength={5000} />
          <div className="panel-footer">
            <span className="char-count">{charCount} / 5000</span>
            <div className="footer-actions">
              {sourceText && <button className="icon-btn" onClick={handleClear}>✕</button>}
              <button className="translate-btn" onClick={handleTranslate} disabled={loading || !sourceText.trim()}>
                {btnLabel()}
              </button>
            </div>
          </div>
        </div>

        <button className="swap-btn" onClick={handleSwap}>⇄</button>

        <div className="panel panel-target">
          <div className="panel-header">
            <div className="lang-tabs">
              {["en", "es", "fr", "de", "pt"].map((lang) => (
                <button key={lang} className={`lang-tab ${targetLang === lang ? "active" : ""}`} onClick={() => setTargetLang(lang)}>
                  {LANG_LABELS[lang]}
                </button>
              ))}
              <select className="lang-select" value={targetLang} onChange={(e) => setTargetLang(e.target.value)}>
                {Object.entries(LANGUAGES).map(([code, name]) => (
                  <option key={code} value={code}>{name}</option>
                ))}
              </select>
            </div>
          </div>
          <div className={`text-output ${loading ? "loading" : ""}`}>
            {targetText || <span className="placeholder">La traducción aparecerá aquí...</span>}
            {loading && mode === "pipeline" && <span className="cursor-blink">|</span>}
          </div>
          <div className="panel-footer">
            <span />
            {targetText && (
              <button className="icon-btn copy-btn" onClick={() => navigator.clipboard.writeText(targetText)}>
                📋 Copiar
              </button>
            )}
          </div>
        </div>
      </main>

      {(mode === "agent" || mode === "multiagent") && (
        <div className="agent-panel">
          <div className="agent-panel-header">
            <span className="agent-title">
              {mode === "agent" ? "🤖 Razonamiento del agente" : "🔀 Pipeline multi-agente"}
            </span>
            <span className="agent-badge">
              {mode === "agent" ? "ReAct pattern" : "4 agentes especializados"}
            </span>
            {agentStatus && <span className="agent-status">{agentStatus}</span>}
          </div>
          <div className="agent-steps">
            {agentSteps.length === 0 && (
              <p className="agent-empty">
                {mode === "agent"
                  ? "El agente mostrará su proceso de pensamiento aquí..."
                  : "Los 4 agentes mostrarán su trabajo aquí..."}
              </p>
            )}
            {agentSteps.map((step, i) => (
              <div key={i} className="agent-step">
                <div className="step-action">
                  <span className="step-icon">{step.icon}</span>
                  <span className="step-label">{step.label}</span>
                  <span className="step-input">{step.input}</span>
                </div>
                {step.result && <div className="step-result">{step.result}</div>}
              </div>
            ))}
          </div>
        </div>
      )}

      <footer className="footer-bar">
        <span>🟢 Ollama local · qwen2.5:7b · 100% privado · sin internet</span>
      </footer>
    </div>
  )
}