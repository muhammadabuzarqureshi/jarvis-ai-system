import { useEffect, useEffectEvent } from 'react'

const WAKE = /\bjar(vis|ves|vez)\b[\s,.!?]*/i
const SILENCE = 2000        // this long without words ends a spoken question
const GIVE_UP = 10000       // nobody speaks after "Yes, Sir?"

export const voiceSupported = () => Boolean(window.SpeechRecognition || window.webkitSpeechRecognition)

// Listens while phase is 'waiting_wake_word' or 'listening'.
export function useVoice(phase, { onWake, onSpeech, onSilence, onProblem }) {
  const wake = useEffectEvent(onWake)
  const speech = useEffectEvent(onSpeech)
  const silence = useEffectEvent(onSilence)
  const problem = useEffectEvent(onProblem)

  useEffect(() => {
    if (phase !== 'waiting_wake_word' && phase !== 'listening') return
    const recognition = new (window.SpeechRecognition || window.webkitSpeechRecognition)()
    recognition.continuous = true
    recognition.interimResults = true
    recognition.lang = 'en-US'

    let active = true
    let finished = ''   // text from before the browser restarted listening
    let current = ''
    const wait = (time) => setTimeout(() => {
      const text = `${finished} ${current}`.trim()
      if (text) speech(text)
      else silence()
    }, time)
    let timer = phase === 'listening' ? wait(GIVE_UP) : undefined

    recognition.onresult = (event) => {
      const results = [...event.results]
      current = results.map((r) => r[0].transcript.trim()).join(' ')
      if (phase === 'listening') {
        clearTimeout(timer)
        timer = wait(SILENCE)
        return
      }
      const latest = results.slice(event.resultIndex).map((r) => r[0].transcript).join(' ')
      if (WAKE.test(latest)) wake()
    }
    recognition.onerror = ({ error }) => {
      if (error === 'no-speech' || error === 'aborted') return
      active = false
      problem(error)
    }
    // Browsers stop listening after a while.
    recognition.onend = () => {
      if (!active) return
      finished = `${finished} ${current}`.trim()
      current = ''
      setTimeout(() => active && recognition.start(), 300)
    }
    recognition.start()

    return () => {
      active = false
      clearTimeout(timer)
      recognition.abort()
    }
  }, [phase])
}
