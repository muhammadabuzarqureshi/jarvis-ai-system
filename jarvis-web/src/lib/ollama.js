export class OllamaError extends Error {}

export async function listModels() {
  const res = await fetch('/api/tags')
  if (!res.ok) throw new OllamaError('I cannot reach Ollama, Sir. Please start it and try again.')
  const data = await res.json()
  return (data.models ?? []).map((m) => m.name)
}

// Network pieces can end in the middle of a line, so the rest is kept for the next one.
export async function* readLines(stream) {
  const reader = stream.getReader()
  const decoder = new TextDecoder()
  let rest = ''
  try {
    while (true) {
      const { done, value } = await reader.read()
      rest += done ? decoder.decode() : decoder.decode(value, { stream: true })
      const lines = rest.split('\n')
      rest = lines.pop()
      yield* lines.filter((line) => line.trim())
      if (done) break
    }
    if (rest.trim()) yield rest
  } finally {
    reader.cancel().catch(() => {})
  }
}

export async function* chat(model, messages, { signal, options } = {}) {
  let res
  try {
    res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model, messages, stream: true, options }),
      signal,
    })
  } catch (err) {
    if (err.name === 'AbortError') throw err
    throw new OllamaError('The J.A.R.V.I.S. server is not running, Sir.')
  }
  if (!res.ok) {
    const detail = await res.json().then((d) => d.error, () => '')
    if (res.status === 404) throw new OllamaError(`The model '${model}' is not installed, Sir. Run: ollama pull ${model}`)
    if (res.status === 502) throw new OllamaError('I cannot reach Ollama, Sir. Please start it and try again.')
    throw new OllamaError(`Ollama answered with an error (${res.status}), Sir. ${detail || ''}`.trim())
  }
  for await (const line of readLines(res.body)) {
    const data = JSON.parse(line)
    if (data.error) throw new OllamaError(`The model stopped with an error, Sir. ${data.error}`)
    const piece = data.message?.content
    if (piece) yield piece
  }
}

export async function ask(model, messages, settings) {
  let text = ''
  for await (const piece of chat(model, messages, settings)) text += piece
  return text
}
