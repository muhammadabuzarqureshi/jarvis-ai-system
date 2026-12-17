// Separates a model's thinking from its answer, also while it is still arriving.
export function splitThinking(text) {
  const thinking = []
  const body = text.replace(/<think>([\s\S]*?)(<\/think>|$)/g, (_, inside) => {
    thinking.push(inside.trim())
    return ''
  })
  return { thinking: thinking.join('\n').trim(), body: body.replace('</think>', '').trim() }
}

export function speakable(text) {
  return splitThinking(text).body
    .replace(/```[\s\S]*?(```|$)/g, ' here is the code, Sir. ')
    .replace(/[*_`#|]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

// Hands finished sentences to the voice while the answer still arrives.
export class SentenceReader {
  constructor(say) {
    this.say = say
    this.spoken = 0
  }

  // Takes the whole answer so far.
  update(text, last = false) {
    const { body } = splitThinking(text)
    while (true) {
      const rest = body.slice(this.spoken)
      const fence = rest.indexOf('```')
      const plain = fence < 0 ? rest : rest.slice(0, fence)
      // With a fence behind it, or at the end, the last sentence is complete too.
      const complete = last || fence >= 0
      const matches = plain.match(complete ? /[\s\S]+?(?:[.!?](?=\s|$)|\n|$)/g : /[^\n]*?[.!?](?=\s)|[^\n]*\n/g)
      for (const sentence of matches ?? []) {
        const clean = speakable(sentence)
        if (clean) this.say(clean)
        this.spoken += sentence.length
      }
      if (fence < 0) return
      const end = rest.indexOf('```', fence + 3)
      if (end < 0 && !last) return
      this.say('here is the code, Sir.')
      this.spoken = end < 0 ? body.length : body.length - rest.length + end + 3
      if (end < 0) return
    }
  }
}
