export const AUTO = 'auto'

const LABELS = [
  ['qwen2.5-coder:14b', 'QWEN-CODER (14B)'], ['qwen2.5-coder:1.5b', 'QWEN-CODER (1.5B)'],
  ['qwen2.5-coder', 'QWEN-CODER'], ['codeqwen', 'CODEQWEN'], ['deepseek-coder', 'DEEPSEEK-CODER'],
  ['deepseek-r1', 'DEEPSEEK-R1'], ['phi4', 'MICROSOFT PHI-4'], ['gemma2', 'GOOGLE GEMMA 2'],
  ['llama3.2', 'META LLAMA 3.2'], ['llama3:', 'META LLAMA 3'],
]

// Ollama can also list models that run on its servers instead of here.
export const isCloud = (name) => /[:-]cloud$/.test(name)

export function modelLabel(name) {
  if (name === AUTO) return 'AUTO (BEST MODEL)'
  const lower = name.toLowerCase()
  const label = LABELS.find(([start]) => lower.startsWith(start))?.[1] ?? name.toUpperCase()
  return isCloud(name) ? `${label} (CLOUD)` : label
}

const ORDER = {
  CODE: ['qwen2.5-coder:14b', 'codeqwen', 'deepseek-coder', 'qwen2.5-coder'],
  DEBUG: ['deepseek-r1', 'phi4', 'llama3:8b', 'qwen2.5-coder'],
  CHAT: ['gemma2', 'llama3:8b', 'llama3.2', 'phi4', 'qwen2.5-coder'],
}

// Automatic choice uses only models on this computer.
export function pickModel(category, models) {
  const local = models.filter((name) => !isCloud(name))
  for (const start of ORDER[category] ?? ORDER.CHAT) {
    const found = local.find((name) => name.toLowerCase().startsWith(start))
    if (found) return found
  }
  return local[0]
}

export function smallModel(models) {
  const local = models.filter((name) => !isCloud(name))
  return local.find((name) => /[:-](0\.5|0\.6|1|1\.2|1\.5|1\.7|2|3)b/.test(name)) ?? local[0]
}

export function readCategory(text) {
  const words = text.replace(/<think>[\s\S]*?<\/think>/g, '').toUpperCase()
  return words.match(/\b(CODE|DEBUG|CHAT)\b/)?.[1] ?? 'CHAT'
}
