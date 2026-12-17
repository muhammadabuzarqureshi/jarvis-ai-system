// Serves the built web app and passes AI calls on to Ollama.
// Needs only Node.js, no packages.
//
//   node server.mjs [--open]
//   PORT=5173  OLLAMA_URL=http://127.0.0.1:11434
import { spawn } from 'node:child_process'
import { createReadStream, existsSync } from 'node:fs'
import { stat } from 'node:fs/promises'
import http from 'node:http'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const DIST = path.join(path.dirname(fileURLToPath(import.meta.url)), 'dist')

const TYPES = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png',
  '.ico': 'image/x-icon', '.json': 'application/json', '.woff2': 'font/woff2', '.woff': 'font/woff',
}

// The app only needs these. Pulling or deleting models stays impossible from the browser.
const API = { '/api/tags': 'GET', '/api/chat': 'POST' }
const MAX_BODY = 5 * 1024 * 1024

function sendJson(res, status, error) {
  res.writeHead(status, { 'Content-Type': 'application/json' })
  res.end(JSON.stringify({ error }))
}

// Other websites must not be able to use the local AI through the visitor's browser.
function isLocal(req, port) {
  const hosts = [`localhost:${port}`, `127.0.0.1:${port}`, `[::1]:${port}`]
  const { host, origin } = req.headers
  return hosts.includes(host) && (!origin || hosts.includes(origin.replace(/^http:\/\//, '')))
}

function forward(req, res, ollama) {
  const { pathname } = new URL(req.url, 'http://localhost')
  if (API[pathname] !== req.method) return sendJson(res, 404, 'Not found')

  const target = new URL(pathname, ollama)
  const headers = { 'Content-Type': 'application/json' }
  if (req.headers['content-length']) headers['Content-Length'] = req.headers['content-length']
  else if (req.method === 'POST') headers['Transfer-Encoding'] = 'chunked'

  const call = http.request(target, { method: req.method, headers }, (answer) => {
    res.writeHead(answer.statusCode, { 'Content-Type': answer.headers['content-type'] || 'application/json' })
    answer.on('error', () => res.destroy())
    answer.pipe(res)
  })
  call.on('error', () => {
    if (res.headersSent) res.destroy()
    else sendJson(res, 502, 'Ollama is not running')
  })
  // Stop the model when the page is closed.
  res.on('close', () => call.destroy())

  let size = 0
  req.on('data', (chunk) => {
    size += chunk.length
    if (size > MAX_BODY && !res.headersSent) {
      sendJson(res, 413, 'The message is too long')
      call.destroy()
    }
  })
  req.pipe(call)
}

async function serveFile(req, res, dist) {
  if (req.method !== 'GET' && req.method !== 'HEAD') return sendJson(res, 405, 'Method not allowed')
  let pathname
  try {
    pathname = decodeURIComponent(new URL(req.url, 'http://localhost').pathname)
  } catch {
    return sendJson(res, 400, 'Bad address')
  }
  let file = path.join(dist, pathname)
  if (file !== dist && !file.startsWith(dist + path.sep)) return sendJson(res, 403, 'Forbidden')

  const isFile = await stat(file).then((s) => s.isFile(), () => false)
  if (!isFile) {
    if (path.extname(pathname)) return sendJson(res, 404, 'Not found')
    file = path.join(dist, 'index.html')
  }
  res.writeHead(200, {
    'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream',
    'Cache-Control': pathname.startsWith('/assets/') ? 'public, max-age=31536000, immutable' : 'no-cache',
    'X-Content-Type-Options': 'nosniff',
    'X-Frame-Options': 'DENY',
    'Referrer-Policy': 'no-referrer',
  })
  if (req.method === 'HEAD') return res.end()
  createReadStream(file).on('error', () => res.destroy()).pipe(res)
}

export function createServer({ ollama = 'http://127.0.0.1:11434', dist = DIST } = {}) {
  const server = http.createServer((req, res) => {
    if (!isLocal(req, server.address().port)) return sendJson(res, 403, 'Only for this computer')
    if (req.url.startsWith('/api/')) return forward(req, res, ollama)
    serveFile(req, res, dist).catch(() => res.destroy())
  })
  return server
}

function openBrowser(url) {
  const [command, args] = process.platform === 'win32' ? ['cmd', ['/c', 'start', '""', url]]
    : process.platform === 'darwin' ? ['open', [url]] : ['xdg-open', [url]]
  spawn(command, args, { stdio: 'ignore', detached: true, windowsVerbatimArguments: true })
    .on('error', () => {})
    .unref()
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const port = Number(process.env.PORT) || 5173
  const url = `http://localhost:${port}`
  const open = process.argv.includes('--open')
  if (!existsSync(path.join(DIST, 'index.html'))) {
    console.error('The web app is not built yet. Run: npm install && npm run build')
    process.exit(1)
  }
  createServer({ ollama: process.env.OLLAMA_URL || undefined })
    .on('error', (err) => {
      if (err.code !== 'EADDRINUSE') throw err
      console.log(`Port ${port} is in use. J.A.R.V.I.S. may already be running at ${url}`)
      if (open) openBrowser(url)
      process.exitCode = 1
    })
    .listen(port, '127.0.0.1', () => {
      console.log(`J.A.R.V.I.S. is online at ${url}  (Ctrl+C to stop)`)
      if (open) openBrowser(url)
    })
}
