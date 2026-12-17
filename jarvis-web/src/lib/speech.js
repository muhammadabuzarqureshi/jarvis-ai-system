function scoreVoice({ name, lang }) {
  const lower = name.toLowerCase()
  let score = lang.startsWith('en-GB') ? 5 : 2
  if (lower.includes('natural')) score += 20
  if (/\b(ryan|guy|george|daniel|male)\b/.test(lower)) score += 10
  if (/\b(female|zira|hazel|susan|heera|samantha)\b/.test(lower)) score -= 50
  return score
}

// Voices with localService = false send the text to their maker.
export function pickVoice(voices) {
  const english = voices.filter((v) => v.lang.startsWith('en'))
  const local = english.filter((v) => v.localService)
  return (local.length ? local : english).sort((a, b) => scoreVoice(b) - scoreVoice(a))[0]
}

export function stopSpeaking() {
  window.speechSynthesis?.cancel()
}

export function say(text) {
  const synth = window.speechSynthesis
  if (!synth || !text) return
  const utterance = new SpeechSynthesisUtterance(text)
  const voice = pickVoice(synth.getVoices())
  if (voice) utterance.voice = voice
  utterance.pitch = 0.95
  synth.speak(utterance)
}

// Calls back when everything has been read aloud. The browsers' own "end"
// event is sometimes missing, so this looks at the state instead.
export function whenQuiet(callback) {
  const timer = setInterval(() => {
    const synth = window.speechSynthesis
    if (synth?.speaking || synth?.pending) return
    clearInterval(timer)
    callback()
  }, 200)
}
