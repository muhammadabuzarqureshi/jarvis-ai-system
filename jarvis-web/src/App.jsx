import { useEffect, useRef, useState } from 'react'
import ArcReactor from './components/ArcReactor'
import SoundWave from './components/SoundWave'
import TerminalChat from './components/TerminalChat'
import { AUTO, modelLabel, pickModel, readCategory, smallModel } from './lib/models'
import { OllamaError, ask, chat, listModels } from './lib/ollama'
import { buildPreview, openPreview } from './lib/preview'
import { say, stopSpeaking, whenQuiet } from './lib/speech'
import { SentenceReader, splitThinking } from './lib/text'
import { useVoice, voiceSupported } from './lib/useVoice'
import './App.css'

const HISTORY = 8

const SYSTEM = "You are J.A.R.V.I.S., a personal AI assistant in the style of the one from Iron Man. "
  + "Address the user as 'Sir'. Keep responses concise, polite and helpful. "
  + 'If you are not sure about something, say so. '
  + 'When the user asks for code or a website, give complete, working code without placeholders.'

const ROUTER = `Sort the user's message into one category.
CODE: write code, build a website or an app.
DEBUG: find errors, math, logic.
CHAT: everything else.
Answer with exactly one word: CODE, DEBUG or CHAT.`

const VOICE_PROBLEMS = {
  'not-allowed': 'The browser blocked the microphone, Sir. Please allow it for this page.',
  'service-not-allowed': 'The browser does not allow speech recognition here, Sir.',
  'audio-capture': 'I cannot find a microphone, Sir.',
  network: 'Speech recognition needs an internet connection, Sir.',
}

async function chooseModel(text, models, signal) {
  if (!pickModel('CHAT', models)) {
    throw new OllamaError('There is no model on this computer yet, Sir. Run: ollama pull qwen2.5-coder:1.5b')
  }
  if (new Set(['CODE', 'DEBUG', 'CHAT'].map((c) => pickModel(c, models))).size === 1) {
    return pickModel('CHAT', models)
  }
  const answer = await ask(smallModel(models), [
    { role: 'system', content: ROUTER }, { role: 'user', content: text },
  ], { signal, options: { temperature: 0 } })
  return pickModel(readCategory(answer), models)
}

function buildMessages(messages, text, workspace) {
  const history = messages.filter((m) => !m.local).slice(-HISTORY).map((m) => ({
    role: m.sender === 'user' ? 'user' : 'assistant',
    // Long code would fill the model's memory. The current code is added below.
    content: m.sender === 'user' ? m.text
      : splitThinking(m.text).body.replace(/```[\s\S]*?```/g, '[code]') || '...',
  }))
  const system = workspace
    ? `${SYSTEM}\n\nThe user's current page. Change this code if they ask for changes:\n\`\`\`html\n${workspace}\n\`\`\``
    : SYSTEM
  return [{ role: 'system', content: system }, ...history, { role: 'user', content: text }]
}

function Clock() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(timer)
  }, [])
  return <span className="live-clock">{now.toLocaleTimeString()}</span>
}

export default function App() {
  // standby, waiting_wake_word, listening, thinking, speaking
  const [status, setStatus] = useState('standby')
  const [voiceOn, setVoiceOn] = useState(false)
  const [activeView, setActiveView] = useState('reactor')
  const [messages, setMessages] = useState([
    { sender: 'jarvis', text: 'At your service, Sir. What can I do for you?', local: true },
  ])
  const [isGenerating, setIsGenerating] = useState(false)
  const [models, setModels] = useState([])
  const [activeModel, setActiveModel] = useState(AUTO)
  const [engine, setEngine] = useState('')      // the model that answers right now
  const [previewHtml, setPreviewHtml] = useState(null)
  const [previewTab, setPreviewTab] = useState('preview')
  const voiceRef = useRef(false)
  const abortRef = useRef(null)

  useEffect(() => {
    listModels().then(setModels, (err) => console.warn(err.message))
    return () => {
      abortRef.current?.abort()
      stopSpeaking()
    }
  }, [])

  const note = (text) => {
    setMessages((prev) => [...prev, { sender: 'jarvis', text, local: true }])
    setActiveView('chat')
  }

  // After an answer: back to the wake word, or to standby.
  const rest = () => setStatus(voiceRef.current ? 'waiting_wake_word' : 'standby')

  const setVoice = (on) => {
    voiceRef.current = on
    setVoiceOn(on)
  }

  async function sendMessage(text) {
    if (!text.trim() || abortRef.current) return
    const controller = new AbortController()
    const { signal } = controller
    abortRef.current = controller
    stopSpeaking()
    setIsGenerating(true)
    setStatus('thinking')
    setEngine('')
    const request = buildMessages(messages, text, previewHtml)
    setMessages((prev) => [...prev, { sender: 'user', text }, { sender: 'jarvis', text: '' }])
    const update = (changes) => setMessages((prev) => [...prev.slice(0, -1), { ...prev.at(-1), ...changes }])

    const reader = new SentenceReader((sentence) => voiceRef.current && say(sentence))
    let answer = ''
    try {
      let model = activeModel
      if (model === AUTO) {
        let available = models
        if (!available.length) {
          available = await listModels()
          setModels(available)
        }
        model = await chooseModel(text, available, signal)
      }
      setEngine(modelLabel(model))
      setActiveView('chat')
      for await (const piece of chat(model, request, { signal })) {
        answer += piece
        update({ text: answer })
        reader.update(answer)
        if (piece.includes('`') && answer.includes('```')) {
          const page = buildPreview(answer)
          if (page) {
            setPreviewHtml(page)
            setPreviewTab('preview')
          }
        }
      }
      if (!splitThinking(answer).body) throw new OllamaError('The model gave an empty answer, Sir.')
      reader.update(answer, true)
    } catch (err) {
      if (err.name === 'AbortError') {
        update({ text: answer ? `${answer}\n\n[stopped]` : '[stopped]', local: !answer })
        stopSpeaking()
      } else {
        if (!(err instanceof OllamaError)) console.error(err)
        const problem = err instanceof OllamaError ? err.message : 'The connection to the model broke off, Sir.'
        update({ text: answer ? `${answer}\n\n${problem}` : problem, local: !answer })
        setActiveView('chat')
        if (voiceRef.current) say(problem)
      }
    } finally {
      abortRef.current = null
      setIsGenerating(false)
      setEngine('')
      if (voiceRef.current) {
        // Listen again only after the last sentence, or Jarvis would hear itself.
        setStatus('speaking')
        whenQuiet(rest)
      } else {
        setStatus('standby')
      }
    }
  }

  useVoice(voiceOn ? status : 'standby', {
    onWake: () => {
      setStatus('speaking')
      setActiveView('reactor')
      say('Yes, Sir?')
      whenQuiet(() => setStatus(voiceRef.current ? 'listening' : 'standby'))
    },
    onSpeech: sendMessage,
    onSilence: rest,
    onProblem: (error) => {
      setVoice(false)
      setStatus('standby')
      note(VOICE_PROBLEMS[error] ?? `Speech recognition stopped (${error}), Sir.`)
    },
  })

  function toggleVoice() {
    if (voiceOn) {
      setVoice(false)
      stopSpeaking()
      if (!isGenerating) setStatus('standby')
    } else if (!voiceSupported()) {
      note('This browser has no speech recognition, Sir. Chrome and Edge have it.')
    } else {
      setVoice(true)
      if (!isGenerating) setStatus('waiting_wake_word')
      setActiveView('reactor')
    }
  }

  return (
    <div className="jarvis-dashboard">
      <header className="hud-header">
        <div className="header-decor left-decor"></div>
        <h1 className="header-title">J.A.R.V.I.S. MAIN FRAME LINK</h1>
        <div className="header-decor right-decor"><Clock /></div>
      </header>

      <main className={`mainframe-viewport ${activeView}`}>
        <div className="left-pane">
          <TerminalChat
            messages={messages}
            onSend={sendMessage}
            onStop={() => abortRef.current?.abort()}
            isGenerating={isGenerating}
            onVoiceToggle={toggleVoice}
            voiceOn={voiceOn}
            status={status}
            activeModel={activeModel}
            models={models}
            onSelectModel={setActiveModel}
            activeView={activeView}
            onBackToReactor={() => setActiveView('reactor')}
            engine={engine}
          />
        </div>

        <div className="right-pane">
          {activeView === 'chat' && previewHtml !== null ? (
            <div className="live-sandbox-container">
              <div className="sandbox-header">
                <div className="sandbox-tabs">
                  {[['preview', 'PREVIEW'], ['editor', 'EDIT CODE']].map(([tab, label]) => (
                    <button
                      key={tab}
                      type="button"
                      className={`sandbox-tab-btn ${previewTab === tab ? 'active' : ''}`}
                      aria-pressed={previewTab === tab}
                      onClick={() => setPreviewTab(tab)}
                    >
                      {label}
                    </button>
                  ))}
                </div>
                <button
                  type="button"
                  className="hud-btn-mini"
                  title="Open the preview in a new tab"
                  onClick={() => openPreview(previewHtml) || note('The browser blocked the new tab, Sir.')}
                >
                  FULLSCREEN PREVIEW
                </button>
                <button
                  type="button"
                  className="hud-btn-mini"
                  title="Close the preview and start with a new page"
                  onClick={() => setPreviewHtml(null)}
                >
                  CLOSE
                </button>
              </div>
              {previewTab === 'preview' ? (
                // No allow-same-origin: generated code must not reach this app or the AI.
                <iframe title="Preview" srcDoc={previewHtml} sandbox="allow-scripts" className="sandbox-iframe" />
              ) : (
                <textarea
                  className="sandbox-editor-textarea"
                  aria-label="Code of the preview"
                  value={previewHtml}
                  onChange={(e) => setPreviewHtml(e.target.value)}
                  spellCheck="false"
                />
              )}
            </div>
          ) : (
            <div className="reactor-container-pane">
              <div className="reactor-shield">
                <ArcReactor
                  status={status}
                  label={activeView === 'chat' ? 'Back to the core screen' : voiceOn ? 'Turn voice off' : 'Turn voice on'}
                  onClick={() => (activeView === 'chat' ? setActiveView('reactor') : toggleVoice())}
                />
                <SoundWave isActive={status !== 'standby'} theme={status === 'listening' ? 'orange' : 'cyan'} />
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  )
}
