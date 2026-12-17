import { useEffect, useRef, useState } from 'react'
import { AUTO, modelLabel } from '../lib/models'
import { buildPreview, openPreview, splitCode } from '../lib/preview'
import { splitThinking } from '../lib/text'
import './TerminalChat.css'

function CodeBlock({ lang, code }) {
  const [label, setLabel] = useState('COPY')
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code)
      setLabel('COPIED')
    } catch {
      setLabel('FAILED')
    }
    setTimeout(() => setLabel('COPY'), 1500)
  }
  return (
    <div className="msg-code-block">
      <div className="code-block-header">
        <span className="code-block-lang">{lang.toUpperCase() || 'CODE'}</span>
        <button type="button" className="copy-code-btn" onClick={copy}>{label}</button>
      </div>
      <pre className="code-block-pre"><code className="code-block-code">{code}</code></pre>
    </div>
  )
}

function Message({ message, isWaiting, engine }) {
  const isUser = message.sender === 'user'
  const { thinking, body } = isUser ? { thinking: '', body: message.text } : splitThinking(message.text)
  const preview = isUser ? null : buildPreview(body)

  return (
    <div className={`chat-message ${isUser ? 'user-message' : 'jarvis-message'}`}>
      <div className="msg-sender">{isUser ? '▶ SIR' : '▼ J.A.R.V.I.S.'}</div>
      <div className="msg-bubble">
        {thinking && (
          <div className="ui-thought-box">
            <div className="thought-header">
              <span className="tech-bracket">[</span> THOUGHT PROCESS <span className="tech-bracket">]</span>
            </div>
            <div className="thought-text">{thinking}</div>
          </div>
        )}
        {body && (
          <div className="msg-text">
            {isUser ? <span className="msg-plain">{body}</span> : splitCode(body).map((part, index) => (
              part.code === undefined
                ? <span key={index} className="msg-plain">{part.text}</span>
                : <CodeBlock key={index} lang={part.lang} code={part.code} />
            ))}
          </div>
        )}
        {isWaiting && !body && !thinking && (
          <div className="stream-loader-container">
            <div className="holographic-router-indicator">
              <span className="bracket">[</span>
              <span className="router-glow-text">{engine ? `${engine} IS WORKING...` : 'CHOOSING A MODEL...'}</span>
              <span className="bracket">]</span>
            </div>
          </div>
        )}
        {preview && (
          <button type="button" className="hud-btn-mini preview-btn" onClick={() => openPreview(preview)}>
            LIVE PREVIEW
          </button>
        )}
      </div>
    </div>
  )
}

const PLACEHOLDERS = {
  waiting_wake_word: "Say 'Jarvis', or type here...",
  listening: 'Listening...',
}
const VOICE_LABELS = { waiting_wake_word: 'SAY JARVIS', listening: 'LISTENING' }

export default function TerminalChat({
  messages, onSend, onStop, isGenerating, onVoiceToggle, voiceOn, status,
  activeModel, models, onSelectModel, activeView, onBackToReactor, engine,
}) {
  const [input, setInput] = useState('')
  const logRef = useRef(null)
  const followRef = useRef(true)

  // Follow the answer, unless the user has scrolled up to read.
  useEffect(() => {
    const log = logRef.current
    if (log && followRef.current) log.scrollTop = log.scrollHeight
  }, [messages, activeView])

  const submit = (event) => {
    event.preventDefault()
    if (!input.trim() || isGenerating) return
    followRef.current = true
    onSend(input.trim())
    setInput('')
  }

  return (
    <div className={`hud-panel terminal-chat-panel ${activeView}-view`}>
      <div className="panel-header terminal-header">
        <span>JARVIS DIALOGUE INTERFACE</span>
        <div className="header-actions">
          {activeView === 'chat' && (
            <button type="button" className="hud-btn-mini" onClick={onBackToReactor}>BACK TO CORE</button>
          )}
          <div className="blinking-cursor-dot"></div>
        </div>
      </div>

      <div
        className="chat-log"
        ref={logRef}
        onScroll={({ currentTarget: log }) => {
          followRef.current = log.scrollHeight - log.scrollTop - log.clientHeight < 60
        }}
      >
        {messages.map((message, index) => (
          <Message
            key={index}
            message={message}
            isWaiting={isGenerating && index === messages.length - 1}
            engine={engine}
          />
        ))}
      </div>

      <form onSubmit={submit} className="terminal-input-form">
        <div className="input-prefix" aria-hidden="true">CMD&gt;</div>
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={PLACEHOLDERS[status] ?? 'INPUT COMMAND FOR JARVIS...'}
          aria-label="Message for Jarvis"
          className="terminal-text-input"
        />
        <select
          value={activeModel}
          onChange={(e) => onSelectModel(e.target.value)}
          disabled={isGenerating}
          className="hud-btn model-dropdown"
          aria-label="AI model"
        >
          {[AUTO, ...models].map((model) => <option key={model} value={model}>{modelLabel(model)}</option>)}
        </select>
        <button
          type="button"
          onClick={onVoiceToggle}
          aria-pressed={voiceOn}
          className={`hud-btn voice-mic-btn ${voiceOn ? 'hud-btn-orange active-mic' : ''}`}
          title="Speak to Jarvis. Chrome and Edge send your speech to Google or Microsoft."
        >
          {voiceOn ? VOICE_LABELS[status] ?? 'VOICE ON' : 'VOICE'}
        </button>
        {isGenerating ? (
          <button type="button" onClick={onStop} className="hud-btn submit-btn">STOP</button>
        ) : (
          <button type="submit" disabled={!input.trim()} className="hud-btn submit-btn">SEND</button>
        )}
      </form>
    </div>
  )
}
