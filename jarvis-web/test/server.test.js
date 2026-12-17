import assert from 'node:assert/strict'
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs'
import http from 'node:http'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { after, before, test } from 'node:test'
import { createServer } from '../server.mjs'

const listen = (server) => new Promise((done) => server.listen(0, '127.0.0.1', () => done(server.address().port)))
let folder, ollama, app, port, aborted

// fetch() does not allow a false Host header or "..", so this uses http.
function call(url, { method = 'GET', headers = {}, body } = {}) {
  return new Promise((done, fail) => {
    const req = http.request({ port, host: '127.0.0.1', path: url, method, headers: { host: `localhost:${port}`, ...headers } },
      (res) => {
        let text = ''
        res.on('data', (c) => { text += c }).on('end', () => done({ status: res.statusCode, headers: res.headers, text }))
      })
    req.on('error', fail)
    req.end(body)
  })
}

before(async () => {
  folder = mkdtempSync(path.join(tmpdir(), 'jarvis-'))
  const dist = path.join(folder, 'dist')
  mkdirSync(path.join(dist, 'assets'), { recursive: true })
  writeFileSync(path.join(dist, 'index.html'), 'HOME')
  writeFileSync(path.join(dist, 'assets', 'a.js'), 'JS')
  writeFileSync(path.join(folder, 'secret.txt'), 'SECRET')

  ollama = http.createServer((req, res) => {
    if (req.url === '/api/tags') return res.end('{"models":[]}')
    let body = ''
    req.on('data', (c) => { body += c }).on('end', () => {
      if (body.includes('slow')) {
        res.write('first\n')
        res.on('close', () => aborted?.())
        return
      }
      res.statusCode = body.includes('missing') ? 404 : 200
      res.end('echo ' + body)
    })
  })
  app = createServer({ ollama: `http://127.0.0.1:${await listen(ollama)}`, dist })
  port = await listen(app)
})
after(() => {
  for (const server of [app, ollama]) {
    server.closeAllConnections()
    server.close()
  }
  rmSync(folder, { recursive: true })
})

test('serves the app', async () => {
  assert.equal((await call('/')).text, 'HOME')
  assert.equal((await call('/some/page')).text, 'HOME')
  const script = await call('/assets/a.js')
  assert.equal(script.text, 'JS')
  assert.match(script.headers['content-type'], /javascript/)
  assert.equal((await call('/assets/none.js')).status, 404)
})

test('does not serve files outside the app', async () => {
  for (const url of ['/../secret.txt', '/..%2fsecret.txt', '/..%5csecret.txt', '/%2e%2e/secret.txt', '/%', '/%00']) {
    assert.ok(!(await call(url)).text.includes('SECRET'), url)
  }
})

test('passes AI calls on to Ollama', async () => {
  assert.equal((await call('/api/tags')).text, '{"models":[]}')
  assert.equal((await call('/api/chat', { method: 'POST', body: 'hello' })).text, 'echo hello')
  assert.equal((await call('/api/chat', { method: 'POST', body: 'missing' })).status, 404)
})

test('blocks everything else', async () => {
  assert.equal((await call('/api/delete', { method: 'DELETE' })).status, 404)
  assert.equal((await call('/api/pull', { method: 'POST' })).status, 404)
  assert.equal((await call('/api/tags', { headers: { host: 'evil.example' } })).status, 403)
  assert.equal((await call('/api/chat', { method: 'POST', headers: { origin: 'https://evil.example' } })).status, 403)
  assert.equal((await call('/api/tags', { headers: { origin: `http://localhost:${port}` } })).status, 200)
  assert.equal((await call('/', { method: 'POST' })).status, 405)
})

test('stops the model when the page goes away', async () => {
  const stopped = new Promise((done) => { aborted = done })
  const controller = new AbortController()
  const res = await fetch(`http://localhost:${port}/api/chat`, { method: 'POST', body: 'slow', signal: controller.signal })
  await res.body.getReader().read()
  controller.abort()
  await stopped
})

test('says when Ollama is not running', async () => {
  const lonely = createServer({ ollama: 'http://127.0.0.1:9' })
  const other = await listen(lonely)
  const res = await fetch(`http://localhost:${other}/api/tags`)
  assert.equal(res.status, 502)
  lonely.closeAllConnections()
  lonely.close()
})
