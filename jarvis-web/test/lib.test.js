import assert from 'node:assert/strict'
import { test } from 'node:test'
import { AUTO, isCloud, modelLabel, pickModel, readCategory, smallModel } from '../src/lib/models.js'
import { readLines } from '../src/lib/ollama.js'
import { buildPreview, splitCode } from '../src/lib/preview.js'
import { pickVoice } from '../src/lib/speech.js'
import { SentenceReader, speakable, splitThinking } from '../src/lib/text.js'

const block = (lang, code) => '```' + lang + '\n' + code + '\n```'

test('code blocks become a page with the real code in it', () => {
  const page = buildPreview([block('html', '<h1>Hi</h1>'), block('css', 'h1{color:red}'), block('js', 'go("$&")')].join('\n'))
  for (const part of ['<h1>Hi</h1>', 'h1{color:red}', 'go("$&")']) assert.ok(page.includes(part))
  assert.ok(!page.includes('${'))
})

test('css and script are put into a full page once', () => {
  const page = buildPreview(block('html', '<!doctype html><html><head></head><body>x</body></html>')
    + block('css', 'a{}') + block('javascript', 'f("$&")'))
  assert.match(page, /<style>\s*a\{\}\s*<\/style>\s*<\/head>/)
  assert.match(page, /f\("\$&"\)\s*<\/script>\s*<\/body>/)
})

test('a closing script tag in a string does not end the script', () => {
  assert.ok(buildPreview(block('js', 'x = "</script>"')).includes('x = "<\\/script>"'))
})

test('only web code gets a preview', () => {
  assert.equal(buildPreview(block('python', 'print("<div>")')), null)
  assert.equal(buildPreview(block('', 'const a = 1')), null)
  assert.equal(buildPreview(block('c++', 'int a;')), null)
  assert.equal(buildPreview('no code'), null)
  assert.ok(buildPreview(block('', '<div>x</div>')))
  assert.ok(buildPreview(block('css', 'a{}')).includes('<button>'))
})

test('text and code are split', () => {
  assert.deepEqual(splitCode('a ' + block('c++', 'x') + ' b'), [{ text: 'a ' }, { lang: 'c++', code: 'x\n' }, { text: ' b' }])
})

test('thinking is separated, also while it arrives', () => {
  assert.deepEqual(splitThinking('<think>a'), { thinking: 'a', body: '' })
  assert.deepEqual(splitThinking('<think>a</think>\nb'), { thinking: 'a', body: 'b' })
  assert.deepEqual(splitThinking('b'), { thinking: '', body: 'b' })
})

test('the voice does not read code or signs', () => {
  assert.equal(speakable('**Yes** ' + block('js', 'x') + ' ok'), 'Yes here is the code, Sir. ok')
})

test('sentences are read once and in order for any piece size', () => {
  const text = '<think>no. no.</think>First one. Version 3.5 is here.\n' + block('py', 'x = 1. y') + '\nLast one'
  for (const size of [1, 2, 7, 1000]) {
    const said = []
    const reader = new SentenceReader((s) => said.push(s))
    for (let end = size; end < text.length + size; end += size) reader.update(text.slice(0, end))
    reader.update(text, true)
    assert.deepEqual(said, ['First one.', 'Version 3.5 is here.', 'here is the code, Sir.', 'Last one'], `size ${size}`)
  }
})

test('lines that arrive in pieces stay whole', async () => {
  const bytes = new TextEncoder().encode('{"a":"é"}\n\n{"b":2}')
  const stream = new ReadableStream({
    start(c) {
      for (const byte of bytes) c.enqueue(Uint8Array.of(byte))
      c.close()
    },
  })
  const lines = []
  for await (const line of readLines(stream)) lines.push(JSON.parse(line))
  assert.deepEqual(lines, [{ a: 'é' }, { b: 2 }])
})

test('automatic choice stays on this computer', () => {
  const models = ['glm-5.3:cloud', 'gpt-oss:120b-cloud', 'llama3:8b', 'qwen2.5-coder:1.5b']
  assert.equal(pickModel('CODE', models), 'qwen2.5-coder:1.5b')
  assert.equal(pickModel('CHAT', models), 'llama3:8b')
  assert.equal(pickModel('DEBUG', models), 'llama3:8b')
  assert.equal(pickModel('CHAT', ['glm-5.3:cloud']), undefined)
  assert.equal(pickModel('CHAT', ['mistral:7b']), 'mistral:7b')
  assert.equal(smallModel(models), 'qwen2.5-coder:1.5b')
  assert.equal(smallModel(['phi4:14b', 'llama3.2:3b']), 'llama3.2:3b')
  assert.ok(isCloud('glm-5.3:cloud'))
})

test('labels and categories', () => {
  assert.equal(modelLabel(AUTO), 'AUTO (BEST MODEL)')
  assert.equal(modelLabel('mistral:7b'), 'MISTRAL:7B')
  assert.equal(modelLabel('glm-5.3:cloud'), 'GLM-5.3:CLOUD (CLOUD)')
  assert.equal(readCategory('<think>CODE?</think> Debug.'), 'DEBUG')
  assert.equal(readCategory('no idea'), 'CHAT')
})

test('a voice on this computer wins over an online voice', () => {
  const voices = [
    { name: 'Microsoft Ryan Online (Natural)', lang: 'en-GB', localService: false },
    { name: 'Microsoft Zira', lang: 'en-US', localService: true },
    { name: 'Microsoft David', lang: 'en-US', localService: true },
    { name: 'Microsoft Hedda', lang: 'de-DE', localService: true },
  ]
  assert.equal(pickVoice(voices).name, 'Microsoft David')
  assert.equal(pickVoice(voices.slice(0, 1)).name, 'Microsoft Ryan Online (Natural)')
  assert.equal(pickVoice([]), undefined)
})
