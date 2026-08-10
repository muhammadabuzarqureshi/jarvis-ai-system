import { useState, useRef, useEffect } from 'react';
import './TerminalChat.css';

const extractCode = (text) => {
  const codeBlockRegex = /```([a-zA-Z]*)\n([\s\S]*?)```/g;
  let match;
  let html = '';
  let css = '';
  let js = '';
  let hasCode = false;

  while ((match = codeBlockRegex.exec(text)) !== null) {
    const lang = match[1].toLowerCase();
    const code = match[2];
    hasCode = true;

    if (lang === 'html') {
      html += code + '\n';
    } else if (lang === 'css') {
      css += code + '\n';
    } else if (lang === 'js' || lang === 'javascript') {
      js += code + '\n';
    } else {
      if (code.trim().startsWith('<') || code.includes('</div>') || code.includes('</body>')) {
        html += code + '\n';
      } else if (code.includes('const ') || code.includes('function ') || code.includes('console.log')) {
        js += code + '\n';
      } else {
        html += code + '\n';
      }
    }
  }

  if (!hasCode) return null;

  let finalHtml = '';
  if (html) {
    if (html.includes('<html') || html.includes('<body')) {
      let page = html;
      if (css) {
        page = page.replace('</head>', `<style>${css}</style></head>`);
        if (page === html) page = `<style>${css}</style>` + page;
      }
      if (js) {
        page = page.replace('</body>', `<script>${js}</script></body>`);
        if (page === html) page = page + `<script>${js}</script>`;
      }
      finalHtml = page;
    } else {
      finalHtml = `
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>J.A.R.V.I.S. Preview</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; padding: 20px; margin: 0; background-color: #0f172a; color: #f1f5f9; }
    \${css}
  </style>
</head>
<body>
  \${html}
  <script>
    \${js}
  </script>
</body>
</html>
      `;
    }
  } else if (js) {
    finalHtml = `
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>J.A.R.V.I.S. JS Execution</title>
  <style>
    body { font-family: monospace; background-color: #1e1e1e; color: #d4d4d4; padding: 20px; margin: 0; }
    #console { border: 1px solid #333; padding: 15px; background: #000; min-height: 300px; border-radius: 5px; overflow-y: auto; white-space: pre-wrap; }
    .log { margin-bottom: 5px; }
    .error { color: #f43f5e; }
  </style>
</head>
<body>
  <h3>J.A.R.V.I.S. Javascript Executor</h3>
  <div id="console"></div>
  <script>
    const consoleDiv = document.getElementById('console');
    const originalLog = console.log;
    const originalError = console.error;
    
    const log = (msg, isError = false) => {
      const line = document.createElement('div');
      line.className = 'log' + (isError ? ' error' : '');
      line.textContent = typeof msg === 'object' ? JSON.stringify(msg, null, 2) : msg;
      consoleDiv.appendChild(line);
      originalLog(msg);
    };
    
    console.log = (...args) => log(args.join(' '));
    console.error = (...args) => log(args.join(' '), true);
    
    window.onerror = (message, source, lineno, colno, error) => {
      log(message + " (line " + lineno + ")", true);
      return true;
    };

    try {
      \${js}
    } catch(e) {
      console.error(e.message);
    }
  </script>
</body>
</html>
    `;
  } else if (css) {
    finalHtml = `
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>J.A.R.V.I.S. CSS Preview</title>
  <style>
    \${css}
  </style>
</head>
<body>
  <h3>J.A.R.V.I.S. CSS Sandbox Preview</h3>
  <hr />
  <button>Futuristic Button</button>
  <div class="card">
    <h4>Sample Card Heading</h4>
    <p>This is a preview element styled with your generated CSS styles.</p>
  </div>
</body>
</html>
    `;
  }

  return finalHtml;
};

const getModelLabel = (modelName) => {
  if (modelName === 'auto') return 'AUTO (HYBRID)';
  const lower = modelName.toLowerCase();
  if (lower.includes('qwen2.5-coder:14b') || lower.includes('qwen2.5-coder:latest')) return 'QWEN-CODER (14B)';
  if (lower.includes('qwen2.5-coder:1.5b')) return 'QWEN-CODER (1.5B)';
  if (lower.includes('codeqwen')) return 'CODEQWEN (7B)';
  if (lower.includes('deepseek-coder')) return 'DEEPSEEK-CODER';
  if (lower.includes('deepseek-r1')) return 'DEEPSEEK-R1 (14B)';
  if (lower.includes('phi4')) return 'MICROSOFT PHI-4';
  if (lower.includes('gemma2')) return 'GOOGLE GEMMA 2';
  if (lower.includes('llama3.2')) return 'META LLAMA 3.2';
  if (lower.includes('llama3')) return 'META LLAMA 3';
  if (lower.includes('glm4')) return 'GLM-4 (9B)';
  if (lower.includes('glm-5.2')) return 'GLM-5.2 (CLOUD)';
  return modelName.split(':')[0].toUpperCase();
};

const renderMessageBody = (text) => {
  if (!text) return null;

  // Split by code blocks
  const parts = text.split(/(```[a-zA-Z]*\n[\s\S]*?```)/g);

  return parts.map((part, index) => {
    if (part.startsWith('```')) {
      // It's a code block
      const match = part.match(/```([a-zA-Z]*)\n([\s\S]*?)```/);
      const lang = match ? match[1] : '';
      const code = match ? match[2] : part;

      return (
        <div key={index} className="msg-code-block">
          <div className="code-block-header">
            <span className="code-block-lang">{lang.toUpperCase() || 'CODE'}</span>
            <button 
              type="button" 
              className="copy-code-btn"
              onClick={() => {
                navigator.clipboard.writeText(code);
                alert('Code copied to clipboard, Sir.');
              }}
            >
              COPY
            </button>
          </div>
          <pre className="code-block-pre">
            <code className="code-block-code">{code}</code>
          </pre>
        </div>
      );
    } else {
      // It's regular text
      return (
        <span key={index} style={{ whiteSpace: 'pre-wrap' }}>
          {part}
        </span>
      );
    }
  });
};

export default function TerminalChat({ messages, onSendMessage, isGenerating, onVoiceToggle, isListening, activeModel, localModels, onSelectModel, activeView, onBackToReactor, routingStatus, engagedCore }) {
  const [input, setInput] = useState('');
  const messagesEndRef = useRef(null);

  // Auto-scroll chat to the bottom
  useEffect(() => {
    if (activeView === 'chat') {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, activeView]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim() || isGenerating) return;
    onSendMessage(input.trim());
    setInput('');
  };

  const parseMessage = (text) => {
    if (text.includes('<think>')) {
      const parts = text.split('</think>');
      if (parts.length > 1) {
        return {
          thinking: parts[0].replace('<think>', '').trim(),
          body: parts[1].trim()
        };
      } else {
        return {
          thinking: text.replace('<think>', '').trim(),
          body: ''
        };
      }
    }
    return { thinking: '', body: text };
  };

  return (
    <div className={`hud-panel terminal-chat-panel ${activeView}-view`}>
      <div className="panel-header terminal-header">
        <span>JARVIS DIALOGUE INTERFACE</span>
        <div className="header-actions">
          {activeView === 'chat' && (
            <button 
              type="button" 
              className="hud-btn-mini" 
              onClick={onBackToReactor}
              title="Return to Core Screen"
            >
              BACK TO CORE
            </button>
          )}
          <div className="blinking-cursor-dot"></div>
        </div>
      </div>
      
      <div className="chat-log">
        {messages.map((msg, idx) => {
          const isUser = msg.sender === 'user';
          const { thinking, body } = parseMessage(msg.text);
          const previewHtml = !isUser ? extractCode(msg.text) : null;

          return (
            <div key={idx} className={`chat-message ${isUser ? 'user-message' : 'jarvis-message'}`}>
              <div className="msg-sender">
                {isUser ? '▶ SIR' : '▼ J.A.R.V.I.S.'}
              </div>
              <div className="msg-bubble">
                {/* Thinking box if reasoner model */}
                {thinking && (
                  <div className="ui-thought-box">
                    <div className="thought-header">
                      <span className="tech-bracket">[</span> THOUGHT PROCESS <span className="tech-bracket">]</span>
                    </div>
                    <div className="thought-text">{thinking}</div>
                  </div>
                )}
                {/* Message text */}
                {body && <div className="msg-text">{renderMessageBody(body)}</div>}
                
                {/* Loading indicator inside active streaming message */}
                {!body && !thinking && isGenerating && idx === messages.length - 1 && (
                  <div className="stream-loader-container">
                    {routingStatus ? (
                      <div className="holographic-router-indicator">
                        <span className="bracket">[</span>
                        <span className="router-glow-text">
                          {routingStatus === 'classifying' 
                            ? 'MAINFRAME ROUTING: ANALYZING TASK STRUCTURE...' 
                            : `MAINFRAME ROUTING: ENGAGING ${engagedCore}`}
                        </span>
                        <span className="bracket">]</span>
                      </div>
                    ) : (
                      <div className="stream-loader">
                        <span className="dot">.</span><span className="dot">.</span><span className="dot">.</span>
                      </div>
                    )}
                  </div>
                )}

                {/* Live Preview Button */}
                {previewHtml && (
                  <div>
                    <button
                      type="button"
                      className="hud-btn-mini preview-btn"
                      onClick={() => {
                        const newWindow = window.open();
                        if (newWindow) {
                          newWindow.document.open();
                          newWindow.document.write(previewHtml);
                          newWindow.document.close();
                        } else {
                          alert("Pop-up blocker is active, Sir. Please allow pop-ups for this domain.");
                        }
                      }}
                    >
                      🚀 LIVE PREVIEW
                    </button>
                  </div>
                )}
              </div>
            </div>
          );
        })}
        <div ref={messagesEndRef} />
      </div>

      <form onSubmit={handleSubmit} className="terminal-input-form">
        <div className="input-prefix">CMD&gt;</div>
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={isListening === 'waiting_wake_word' ? "Say 'Jarvis' to start speaking..." : isListening === 'listening' ? "Listening..." : "INPUT COMMAND FOR JARVIS..."}
          disabled={isGenerating || isListening === 'listening'}
          className="terminal-text-input"
        />
        
        {/* Model Selection Dropdown */}
        <select
          value={activeModel}
          onChange={(e) => onSelectModel(e.target.value)}
          disabled={isGenerating || isListening === 'listening'}
          className="hud-btn model-dropdown"
          title="Switch AI Model"
        >
          {localModels.map(model => (
            <option key={model} value={model}>
              {getModelLabel(model)}
            </option>
          ))}
        </select>

        {/* Futuristic Audio Mic button */}
        <button
          type="button"
          onClick={onVoiceToggle}
          className={`hud-btn voice-mic-btn ${(isListening === 'listening' || isListening === 'waiting_wake_word') ? 'hud-btn-orange active-mic' : ''}`}
          title="Toggle Voice input"
        >
          {isListening === 'waiting_wake_word' ? 'SAY JARVIS' : isListening === 'listening' ? 'LISTENING' : 'VOICE'}
        </button>

        <button
          type="submit"
          disabled={!input.trim() || isGenerating}
          className="hud-btn submit-btn"
        >
          SEND
        </button>
      </form>
    </div>
  );
}
