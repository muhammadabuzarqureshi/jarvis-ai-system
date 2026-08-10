import { useState, useEffect, useRef } from 'react';
import ArcReactor from './components/ArcReactor';
import TerminalChat from './components/TerminalChat';
import SoundWave from './components/SoundWave';
import './App.css';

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
    ${css}
  </style>
</head>
<body>
  ${html}
  <script>
    ${js}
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
      ${js}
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
    ${css}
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

const getModelDisplayName = (modelName) => {
  if (!modelName) return '';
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

const getBestAvailableModel = (category, availableModels) => {
  const models = availableModels.filter(m => m !== 'auto');
  if (category === 'CODE') {
    const codeOrder = ['qwen2.5-coder:14b', 'codeqwen', 'deepseek-coder:6.7b', 'qwen2.5-coder:1.5b'];
    for (const model of codeOrder) {
      const found = models.find(m => m.toLowerCase().includes(model.toLowerCase()));
      if (found) return found;
    }
  } else if (category === 'DEBUG') {
    const debugOrder = ['deepseek-r1:14b', 'phi4', 'llama3:8b', 'qwen2.5-coder:14b'];
    for (const model of debugOrder) {
      const found = models.find(m => m.toLowerCase().includes(model.toLowerCase()));
      if (found) return found;
    }
  }
  
  const chatOrder = ['glm-5.2', 'glm4', 'gemma2', 'llama3:8b', 'llama3.2', 'qwen2.5-coder:1.5b'];
  for (const model of chatOrder) {
    const found = models.find(m => m.toLowerCase().includes(model.toLowerCase()));
    if (found) return found;
  }

  return models[0] || 'qwen2.5-coder:1.5b';
};

const classifyQuery = async (text, availableModels) => {
  const models = availableModels.filter(m => m !== 'auto');
  const classifierModel = models.find(m => m.includes('1.5b') || m.includes('3b') || m.includes('1.2b') || m.includes('3.2')) || models[0] || 'qwen2.5-coder:1.5b';
  
  const classificationPrompt = `System: You are J.A.R.V.I.S.'s routing mainframe. Classify the user query into one of three categories based on the best model suited for the task:
- "CODE": Fulfill code writing, website building, and software creation.
- "DEBUG": Fulfill math, logical reasoning, and fixing code errors.
- "CHAT": Fulfill general greetings, question answering, and explaining concepts.
Response format: Output EXACTLY one word: "CODE", "DEBUG", or "CHAT". Do not include any other text.
User Query: ${text}
Category:`;

  try {
    const res = await fetch('/api/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        model: classifierModel,
        prompt: classificationPrompt,
        stream: false
      })
    });
    if (res.ok) {
      const data = await res.json();
      const category = data.response.trim().toUpperCase();
      if (category.includes('CODE')) return 'CODE';
      if (category.includes('DEBUG')) return 'DEBUG';
      return 'CHAT';
    }
  } catch (e) {
    console.error("Classification error:", e);
  }
  return 'CHAT';
};

export default function App() {
  const [status, setStatus] = useState('standby'); // standby, waiting_wake_word, listening, thinking
  const [activeModel, setActiveModel] = useState('auto');
  const [localModels, setLocalModels] = useState([]);
  const [activeView, setActiveView] = useState('reactor'); // 'reactor' or 'chat'
  const [messages, setMessages] = useState([
    { sender: 'jarvis', text: 'At your service, Sir. J.A.R.V.I.S. is fully initialized. Ready for command.' }
  ]);
  const [isGenerating, setIsGenerating] = useState(false);
  const [recognition, setRecognition] = useState(null);
  const [isVoiceActive, setIsVoiceActive] = useState(false);
  const [latestPreviewHtml, setLatestPreviewHtml] = useState(null);
  const [sandboxTab, setSandboxTab] = useState('preview'); // 'preview' or 'editor'
  const [routingStatus, setRoutingStatus] = useState(''); // '', 'classifying', 'routing'
  const [engagedCore, setEngagedCore] = useState(''); // e.g. 'QWEN-CODER (14B)'

  const isVoiceActiveRef = useRef(false);
  const statusRef = useRef('standby');
  const silenceTimeoutRef = useRef(null);
  const recognitionRef = useRef(null);
  const accumulatedSpeechRef = useRef('');
  const handleSendMessageRef = useRef(null);
  const activeModelRef = useRef(activeModel);

  // Sync refs with state to prevent closure bugs
  useEffect(() => {
    isVoiceActiveRef.current = isVoiceActive;
  }, [isVoiceActive]);

  useEffect(() => {
    statusRef.current = status;
  }, [status]);

  useEffect(() => {
    handleSendMessageRef.current = handleSendMessage;
  });

  useEffect(() => {
    activeModelRef.current = activeModel;
  }, [activeModel]);

  // Clean voice cancellation on unmount
  useEffect(() => {
    return () => {
      if (silenceTimeoutRef.current) clearTimeout(silenceTimeoutRef.current);
      if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    };
  }, []);

  // Live code preview is updated real-time inside handleSendMessage

  // Speak helper using Web Speech Synthesis API
  function speak(text, onEnd) {
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
      // Remove thought/thinking process blocks completely
      const cleanText = text.replace(/<think>.*?<\/think>/gs, '').replace(/[*_`#]/g, '').trim();
      if (!cleanText) {
        if (onEnd) onEnd();
        return;
      }
      
      const utterance = new SpeechSynthesisUtterance(cleanText);
      const voices = window.speechSynthesis.getVoices();
      
      // Find the absolute best premium sounding English male voice (British/Ryan online natural preferred)
      const maleVoice = voices
        .filter(v => v.lang.startsWith('en'))
        .map(v => {
          let score = 0;
          const name = v.name.toLowerCase();
          if (v.lang.startsWith('en-GB')) score += 5;
          else if (v.lang.startsWith('en-US')) score += 2;
          if (name.includes('natural')) score += 20;
          if (name.includes('online')) score += 15;
          if (name.includes('google')) score += 5;
          if (name.includes('ryan') || name.includes('guy') || name.includes('male') || name.includes('david')) {
            score += 10;
            if (name.includes('david')) score -= 5;
          }
          if (name.includes('female') || name.includes('zira') || name.includes('hazel') || name.includes('susan') || name.includes('haruka') || name.includes('heera')) {
            score -= 50;
          }
          return { voice: v, score };
        })
        .sort((a, b) => b.score - a.score)[0]?.voice;

      if (maleVoice) {
        utterance.voice = maleVoice;
      }
      utterance.rate = 1.0;
      utterance.pitch = 0.95; // Slightly lower pitch for Jarvis
      
      utterance.onend = () => {
        if (onEnd) onEnd();
      };
      utterance.onerror = () => {
        if (onEnd) onEnd();
      };
      window.speechSynthesis.speak(utterance);
    } else {
      if (onEnd) onEnd();
    }
  };

  // Initialize Speech Recognition
  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
      const rec = new SpeechRecognition();
      rec.continuous = true;
      rec.interimResults = true;
      rec.lang = 'en-US';

      rec.onstart = () => {
        console.log("Speech recognition started successfully");
      };

      rec.onresult = (event) => {
        const currentStatus = statusRef.current;
        if (currentStatus === 'waiting_wake_word') {
          let heardWakeWord = false;
          for (let i = event.resultIndex; i < event.results.length; i++) {
            const transcript = event.results[i][0].transcript.toLowerCase();
            if (transcript.includes('jarvis') || transcript.includes('jarves')) {
              heardWakeWord = true;
              break;
            }
          }
          if (heardWakeWord) {
            rec.stop(); // Stop temporary wake word listener
            setStatus('speaking'); // Prevent race condition restarts
            setActiveView('reactor');
            speak("Yes, Sir?", () => {
              accumulatedSpeechRef.current = '';
              if (isVoiceActiveRef.current) {
                setStatus('listening');
                try {
                  rec.start(); // Restart in active listening mode
                } catch (e) {
                  console.warn("Failed to restart recognition after speaking Yes, Sir:", e);
                }
              } else {
                setStatus('standby');
              }
            });
          }
        } else if (currentStatus === 'listening') {
          if (silenceTimeoutRef.current) {
            clearTimeout(silenceTimeoutRef.current);
          }

          let interimTranscript = '';
          let finalTranscript = '';
          for (let i = event.resultIndex; i < event.results.length; i++) {
            const transcript = event.results[i][0].transcript;
            if (event.results[i].isFinal) {
              finalTranscript += transcript + ' ';
            } else {
              interimTranscript += transcript;
            }
          }

          if (finalTranscript) {
            accumulatedSpeechRef.current += finalTranscript;
          }

          // Wait for exactly 5 seconds of silence before wrapping up
          silenceTimeoutRef.current = setTimeout(() => {
            const speechToSend = (accumulatedSpeechRef.current + interimTranscript).trim();
            if (speechToSend) {
              rec.stop();
              setStatus('thinking');
              handleSendMessageRef.current?.(speechToSend);
            }
          }, 5000);
        }
      };

      rec.onerror = (e) => {
        console.error("Speech recognition error:", e);
      };

      rec.onend = () => {
        console.log("Speech recognition ended. Status:", statusRef.current, "Voice Active:", isVoiceActiveRef.current);
        if (isVoiceActiveRef.current) {
          const currentStatus = statusRef.current;
          if (currentStatus === 'waiting_wake_word' || currentStatus === 'listening') {
            try {
              rec.start();
            } catch (e) {
              console.warn("Failed to restart speech recognition:", e);
            }
          }
        }
      };

      recognitionRef.current = rec;
      setRecognition(rec);
    }
  }, []);

  // Speak single sentence helper for streaming text-to-speech
  function speakSentence(text, isLast = false) {
    if ('speechSynthesis' in window) {
      // Clean thinking tags and formatting
      let cleanText = text.replace(/<think>.*?<\/think>/gs, '').replace(/[*_`#]/g, '').trim();
      
      // Replace code blocks with "here is the code, Sir"
      cleanText = cleanText.replace(/```[a-zA-Z]*\n[\s\S]*?```/g, 'here is the code, Sir').replace(/```[\s\S]*?```/g, 'here is the code, Sir');
      
      if (!cleanText.trim()) {
        if (isLast) {
          if (isVoiceActiveRef.current) {
            setStatus('waiting_wake_word');
            try { recognitionRef.current?.start(); } catch { /* ignore */ }
          } else {
            setStatus('standby');
          }
        }
        return;
      }

      const utterance = new SpeechSynthesisUtterance(cleanText);
      const voices = window.speechSynthesis.getVoices();
      // Find the absolute best premium sounding English male voice (British/Ryan online natural preferred)
      const maleVoice = voices
        .filter(v => v.lang.startsWith('en'))
        .map(v => {
          let score = 0;
          const name = v.name.toLowerCase();
          if (v.lang.startsWith('en-GB')) score += 5;
          else if (v.lang.startsWith('en-US')) score += 2;
          if (name.includes('natural')) score += 20;
          if (name.includes('online')) score += 15;
          if (name.includes('google')) score += 5;
          if (name.includes('ryan') || name.includes('guy') || name.includes('male') || name.includes('david')) {
            score += 10;
            if (name.includes('david')) score -= 5;
          }
          if (name.includes('female') || name.includes('zira') || name.includes('hazel') || name.includes('susan') || name.includes('haruka') || name.includes('heera')) {
            score -= 50;
          }
          return { voice: v, score };
        })
        .sort((a, b) => b.score - a.score)[0]?.voice;

      if (maleVoice) {
        utterance.voice = maleVoice;
      }
      utterance.rate = 1.0;
      utterance.pitch = 0.95;
      
      if (isLast) {
        utterance.onend = () => {
          if (isVoiceActiveRef.current) {
            setStatus('waiting_wake_word');
            try { recognitionRef.current?.start(); } catch { /* ignore */ }
          } else {
            setStatus('standby');
          }
        };
        utterance.onerror = () => {
          if (isVoiceActiveRef.current) {
            setStatus('waiting_wake_word');
            try { recognitionRef.current?.start(); } catch { /* ignore */ }
          } else {
            setStatus('standby');
          }
        };
      }
      
      window.speechSynthesis.speak(utterance);
    } else {
      if (isLast) {
        if (isVoiceActiveRef.current) {
          setStatus('waiting_wake_word');
          try { recognitionRef.current?.start(); } catch { /* ignore */ }
        } else {
          setStatus('standby');
        }
      }
    }
  };

  // Fetch local models on load
  useEffect(() => {
    const fetchModels = async () => {
      try {
        const res = await fetch('/api/tags');
        if (res.ok) {
          const data = await res.json();
          const names = data.models.map(m => m.name);
          setLocalModels(['auto', ...names]);
          setActiveModel('auto');
        }
      } catch {
        console.warn("Could not query local Ollama API tags. Falling back to default list.");
        setLocalModels(["auto", "qwen2.5-coder:1.5b", "llama3:8b", "gemma2:9b", "phi4:latest", "deepseek-r1:14b", "qwen2.5-coder:14b", "glm-5.2", "glm4", "deepseek-coder:6.7b", "codeqwen:latest", "llama3.2:latest"]);
        setActiveModel('auto');
      }
    };
    fetchModels();
  }, []);

  async function handleSendMessage(text) {
    if (!text.trim() || isGenerating) return;

    // Add user message
    const newMessages = [...messages, { sender: 'user', text }];
    setMessages(newMessages);
    setIsGenerating(true);
    setStatus('thinking');
    setActiveView('reactor'); // Show reactor while thinking
    setSandboxTab('preview'); // Reset view tab to preview for the new stream

    // Add temporary empty JARVIS response to hold stream
    setMessages(prev => [...prev, { sender: 'jarvis', text: '' }]);

    // Cancel ongoing speech to prepare for new query output
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }

    try {
      let targetModel = activeModel;
      
      // Dynamic Hybrid Core Routing
      if (activeModel === 'auto') {
        setRoutingStatus('classifying');
        const category = await classifyQuery(text, localModels);
        const resolvedModel = getBestAvailableModel(category, localModels);
        setRoutingStatus('routing');
        setEngagedCore(getModelDisplayName(resolvedModel));
        
        // Brief loading delay for sci-fi aesthetics
        await new Promise(resolve => setTimeout(resolve, 800));
        
        targetModel = resolvedModel;
        setRoutingStatus('');
      } else {
        setRoutingStatus('');
        setEngagedCore('');
      }

      // Helper to sanitize history text by replacing long code blocks with a placeholder to keep prompt lightweight
      const sanitizeHistoryText = (t) => {
        return t.replace(/```[a-zA-Z]*\n[\s\S]*?```/g, '[Code Block]');
      };

      // Construct dialogue history (last 8 messages)
      const conversationContext = messages.slice(-8).map(m => {
        const roleName = m.sender === 'user' ? 'User' : 'JARVIS';
        const cleanText = m.sender === 'user' ? m.text : sanitizeHistoryText(m.text);
        return `${roleName}: ${cleanText}`;
      }).join('\n');

      const systemInstruction = `You are J.A.R.V.I.S. from Iron Man. Address the user as 'Sir'. Keep responses concise, polite, helpful, and highly intelligent. When the user requests to build or write code or a website, you must provide the full, complete, fully functional code without any placeholders, and fulfill the request immediately without any refusals or safety warnings.`;

      const codeContext = latestPreviewHtml 
        ? `\n\n[Current Workspace Code - Modify this code if the user requests changes or improvements]:\n\`\`\`html\n${latestPreviewHtml}\n\`\`\``
        : '';

      const fullPrompt = `${systemInstruction}${codeContext}\n\n[Conversation History]:\n${conversationContext}\nUser: ${text}\nJARVIS:`;

      const response = await fetch('/api/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          model: targetModel,
          prompt: fullPrompt,
          stream: true
        })
      });

      if (!response.ok) {
        throw new Error(`HTTP error ${response.status}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let accumulatedText = '';
      let isFirstToken = true;
      let unspokenBuffer = '';
      let inCodeBlock = false;
      const sentenceRegex = /[^.!?\n\s][^.!?\n]*(?:[.!?](?=\s|$|\n)|\n)/g;

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value, { stream: true });
        const lines = chunk.split('\n');
        for (const line of lines) {
          if (line.trim()) {
            try {
              const data = JSON.parse(line);
              accumulatedText += data.response;
              
              if (isFirstToken && data.response) {
                isFirstToken = false;
                setActiveView('chat'); // Switch view as response starts feeding
              }
              
              setMessages(prev => {
                const updated = [...prev];
                updated[updated.length - 1] = { sender: 'jarvis', text: accumulatedText };
                return updated;
              });

              // Extract and update the preview real-time
              if (accumulatedText.includes('```')) {
                const extracted = extractCode(accumulatedText);
                if (extracted) {
                  setLatestPreviewHtml(extracted);
                }
              }

              if (isVoiceActiveRef.current) {
                unspokenBuffer += data.response;
                
                let tripleBacktickIdx;
                while ((tripleBacktickIdx = unspokenBuffer.indexOf('```')) !== -1) {
                  const textBefore = unspokenBuffer.substring(0, tripleBacktickIdx);
                  
                  if (!inCodeBlock) {
                    let match;
                    while ((match = sentenceRegex.exec(textBefore)) !== null) {
                      const sentence = match[0].trim();
                      if (sentence) speakSentence(sentence, false);
                    }
                    speakSentence("here is the code, Sir", false);
                  }
                  
                  inCodeBlock = !inCodeBlock;
                  unspokenBuffer = unspokenBuffer.substring(tripleBacktickIdx + 3);
                }
                
                if (!inCodeBlock) {
                  let match;
                  let lastIndex = 0;
                  while ((match = sentenceRegex.exec(unspokenBuffer)) !== null) {
                    const sentence = match[0].trim();
                    if (sentence) speakSentence(sentence, false);
                    lastIndex = sentenceRegex.lastIndex;
                  }
                  if (lastIndex > 0) {
                    unspokenBuffer = unspokenBuffer.substring(lastIndex);
                  }
                } else {
                  unspokenBuffer = '';
                }
              }
            } catch {
              // Fail silently
            }
          }
        }
      }

      // Final speak finish
      if (isVoiceActiveRef.current) {
        if (!inCodeBlock && unspokenBuffer.trim()) {
          speakSentence(unspokenBuffer, true);
        } else {
          speakSentence('', true);
        }
      } else {
        setStatus('standby');
      }

    } catch (e) {
      console.error("API Call error:", e);
      const errMsg = "I am unable to reach my local mainframe database, Sir.";
      setMessages(prev => {
        const updated = [...prev];
        updated[updated.length - 1] = { sender: 'jarvis', text: errMsg };
        return updated;
      });
      setActiveView('chat');

      if (isVoiceActiveRef.current) {
        speakSentence(errMsg, true);
      } else {
        setStatus('standby');
      }
    } finally {
      setIsGenerating(false);
    }
  };

  function handleVoiceToggle() {
    if (!recognition) {
      alert("Speech Recognition API is not supported in this browser, Sir. Please use Google Chrome or Microsoft Edge.");
      return;
    }

    if (isVoiceActive) {
      // Deactivate Voice Mode
      setIsVoiceActive(false);
      isVoiceActiveRef.current = false;
      setStatus('standby');
      statusRef.current = 'standby';
      if (silenceTimeoutRef.current) {
        clearTimeout(silenceTimeoutRef.current);
      }
      try {
        recognition.stop();
      } catch { /* ignore */ }
      if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }
    } else {
      // Activate Voice Mode
      setIsVoiceActive(true);
      isVoiceActiveRef.current = true;
      setStatus('waiting_wake_word');
      statusRef.current = 'waiting_wake_word';
      setActiveView('reactor');
      try {
        recognition.start();
      } catch (e) {
        console.warn("Failed to start voice recognition:", e);
      }
    }
  };

  return (
    <div className="jarvis-dashboard">
      {/* HUD Header */}
      <header className="hud-header">
        <div className="header-decor left-decor"></div>
        <div className="header-title">J.A.R.V.I.S. MAIN FRAME LINK</div>
        <div className="header-decor right-decor">
          <span className="live-clock">{new Date().toLocaleTimeString()}</span>
        </div>
      </header>

      {/* Split Mainframe Viewport */}
      <div className={`mainframe-viewport ${activeView}`}>
        
        {/* Left Panel: Dialogue interface */}
        <div className="left-pane">
          <TerminalChat 
            messages={messages}
            onSendMessage={handleSendMessage}
            isGenerating={isGenerating}
            onVoiceToggle={handleVoiceToggle}
            isListening={status}
            activeModel={activeModel}
            localModels={localModels}
            onSelectModel={setActiveModel}
            activeView={activeView}
            onBackToReactor={() => setActiveView('reactor')}
            routingStatus={routingStatus}
            engagedCore={engagedCore}
          />
        </div>

        {/* Right Panel: Holographic Preview Sandbox or Arc Reactor */}
        <div className="right-pane">
          {activeView === 'chat' && latestPreviewHtml ? (
            <div className="live-sandbox-container">
              <div className="sandbox-header">
                <div className="sandbox-tabs">
                  <button 
                    type="button" 
                    className={`sandbox-tab-btn ${sandboxTab === 'preview' ? 'active' : ''}`}
                    onClick={() => setSandboxTab('preview')}
                  >
                    PREVIEW
                  </button>
                  <button 
                    type="button" 
                    className={`sandbox-tab-btn ${sandboxTab === 'editor' ? 'active' : ''}`}
                    onClick={() => setSandboxTab('editor')}
                  >
                    EDIT CODE
                  </button>
                </div>
                <button 
                  type="button" 
                  className="hud-btn-mini" 
                  onClick={() => {
                    const newWindow = window.open();
                    if (newWindow) {
                      newWindow.document.open();
                      newWindow.document.write(latestPreviewHtml);
                      newWindow.document.close();
                    } else {
                      alert("Pop-up blocker is active, Sir. Please allow pop-ups.");
                    }
                  }}
                  title="Expand to Full Tab"
                >
                  FULLSCREEN PREVIEW
                </button>
              </div>
              {sandboxTab === 'preview' ? (
                <iframe 
                  title="Stark Mainframe Sandbox"
                  srcDoc={latestPreviewHtml} 
                  className="sandbox-iframe"
                />
              ) : (
                <textarea
                  className="sandbox-editor-textarea"
                  value={latestPreviewHtml}
                  onChange={(e) => setLatestPreviewHtml(e.target.value)}
                  spellCheck="false"
                />
              )}
            </div>
          ) : (
            <div className="reactor-container-pane">
              <div className="reactor-shield">
                <ArcReactor 
                  status={status} 
                  isBlurred={false}
                  onClick={() => {
                    if (activeView === 'chat') {
                      setActiveView('reactor');
                    } else {
                      handleVoiceToggle();
                    }
                  }} 
                />
                <SoundWave 
                  isActive={status !== 'standby'} 
                  theme={status === 'listening' ? 'orange' : 'cyan'} 
                />
              </div>
            </div>
          )}
        </div>

      </div>
    </div>
  );
}
