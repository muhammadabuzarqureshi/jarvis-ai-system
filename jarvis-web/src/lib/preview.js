// Turns the code blocks of an answer into one page for the preview.

const CODE_BLOCK = /```([\w+#-]*)[^\S\n]*\n([\s\S]*?)```/g
const WEB = { html: 'html', css: 'css', js: 'js', javascript: 'js' }

export function splitCode(text) {
  const parts = []
  let last = 0
  for (const match of text.matchAll(CODE_BLOCK)) {
    if (match.index > last) parts.push({ text: text.slice(last, match.index) })
    parts.push({ lang: match[1].toLowerCase(), code: match[2] })
    last = match.index + match[0].length
  }
  if (last < text.length) parts.push({ text: text.slice(last) })
  return parts
}

function guessKind({ lang, code }) {
  if (lang) return WEB[lang]
  // No language given: only a page is clear enough to preview.
  return /^\s*<(!doctype|html|body|div|main|section|button|form|h1|svg)\b/i.test(code) ? 'html' : undefined
}

// A function as replacement, so that "$&" in the code stays as it is.
function insertBefore(page, tag, addition) {
  const at = page.toLowerCase().lastIndexOf(tag)
  return at < 0 ? null : page.slice(0, at) + addition + page.slice(at)
}

// A closing tag inside a script would end the script too early.
const safeScript = (js) => js.replace(/<\/(script)/gi, '<\\/$1')

const SCRIPT_CONSOLE = `
const out = document.getElementById('console');
const show = (args, isError) => {
  const line = document.createElement('div');
  if (isError) line.className = 'error';
  line.textContent = args.map((a) => (typeof a === 'object' ? JSON.stringify(a, null, 2) : String(a))).join(' ');
  out.appendChild(line);
};
console.log = (...args) => show(args, false);
console.error = (...args) => show(args, true);
window.onerror = (message, _, line) => show([message + ' (line ' + line + ')'], true);
`

export function buildPreview(text) {
  const found = { html: '', css: '', js: '' }
  for (const part of splitCode(text)) {
    if (part.code === undefined) continue
    const kind = guessKind(part)
    if (kind) found[kind] += part.code + '\n'
  }
  const { html, css, js } = found
  const style = css && `<style>\n${css}</style>\n`
  const script = js && `<script>\n${safeScript(js)}</script>\n`

  if (/<(html|body|!doctype)\b/i.test(html)) {
    let page = html
    if (style) page = insertBefore(page, '</head>', style) ?? style + page
    if (script) page = insertBefore(page, '</body>', script) ?? page + script
    return page
  }
  const shell = (extra, body) => `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>J.A.R.V.I.S. Preview</title>
<style>${extra}</style>
${style}</head>
<body>
${body}</body>
</html>
`
  if (html) {
    return shell('body{font-family:system-ui,sans-serif;padding:20px;margin:0;background:#0f172a;color:#f1f5f9}',
      html + script)
  }
  if (js) {
    return shell('body{font-family:monospace;background:#1e1e1e;color:#d4d4d4;padding:20px;margin:0}'
      + '#console{white-space:pre-wrap}.error{color:#f43f5e}',
    `<div id="console"></div>\n<script>${SCRIPT_CONSOLE}</script>\n${script}`)
  }
  if (css) {
    return shell('', '<h1>Heading</h1>\n<p>A paragraph with a <a href="#">link</a>.</p>\n'
      + '<button>Button</button>\n<div class="card"><h2>Card</h2><p>Text in a card.</p></div>\n')
  }
  return null
}

// Opens generated code in a new tab. The sandbox keeps it away from this app.
export function openPreview(html) {
  const tab = window.open('', '_blank')
  if (!tab) return false
  tab.opener = null
  const { document } = tab
  document.title = 'J.A.R.V.I.S. Preview'
  document.body.style.margin = '0'
  const frame = document.createElement('iframe')
  frame.setAttribute('sandbox', 'allow-scripts')
  frame.style.cssText = 'border:0;width:100vw;height:100vh;display:block'
  frame.srcdoc = html
  document.body.appendChild(frame)
  return true
}
