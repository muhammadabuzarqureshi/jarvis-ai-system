import concurrent.futures
import requests
import json
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "jarvis_config.json")

def load_config():
    try:
        with open(CONFIG_PATH, 'r') as f:
            return json.load(f)
    except Exception:
        return {}

def clean_response(text):
    import re
    cleaned = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL)
    cleaned = cleaned.replace('<think>', '').replace('</think>', '')
    return cleaned.strip()

def call_nvidia_model(model_id, system_prompt, user_prompt, api_key):
    url = "https://integrate.api.nvidia.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": model_id,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": 0.4,
        "max_tokens": 2048
    }
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=600)
        if response.status_code == 200:
            res = response.json().get("choices", [{}])[0].get("message", {}).get("content", "")
            return clean_response(res)
    except Exception as e:
        print(f"\033[1;31m[NVIDIA API Error] {e}\033[0m")
    return ""

def call_ollama_model(model_id, system_prompt, user_prompt, url_base):
    url = f"{url_base.rstrip('/')}/api/generate"
    full_prompt = f"{system_prompt}\nUser: {user_prompt}\nJARVIS:"
    payload = {
        "model": model_id,
        "prompt": full_prompt,
        "stream": False
    }
    try:
        response = requests.post(url, json=payload, timeout=600)
        if response.status_code == 200:
            res = response.json().get("response", "")
            return clean_response(res)
    except Exception as e:
        print(f"\033[1;31m[Ollama API Error] {e}\033[0m")
    return ""

def god_mode_generate(prompt, system_prompt):
    """
    Spins up multiple models simultaneously, then uses a judge model to pick the best response.
    """
    config = load_config()
    api_key = config.get("nvidia_api_key", "").strip() or os.environ.get("NVIDIA_API_KEY", "")
    
    competitors = []
    
    # We will race 3 NVIDIA models if key exists, plus local.
    if api_key:
        competitors.append({"provider": "nvidia", "model": "meta/llama-3.1-8b-instruct"})
        competitors.append({"provider": "nvidia", "model": "mistralai/mistral-7b-instruct-v0.3"})
        competitors.append({"provider": "nvidia", "model": "nvidia/nemotron-4-340b-instruct"})
    else:
        competitors.append({"provider": "ollama", "model": config.get("model", "qwen2.5-coder:1.5b")})
        # If no NVIDIA key, we can't race multiple models effectively unless the user has multiple local models.
        # We will just race Ollama twice with different temperatures to simulate it, or just return.
        competitors.append({"provider": "ollama", "model": config.get("model", "qwen2.5-coder:1.5b")})

    responses = {}
    
    def fetch(comp):
        provider = comp["provider"]
        model = comp["model"]
        if provider == "ollama":
            res = call_ollama_model(model, system_prompt, prompt, config.get("ollama_url", "http://localhost:11434"))
        else:
            res = call_nvidia_model(model, system_prompt, prompt, api_key)
        return (model, res)

    print("\n\033[1;35m[G0DM0D3]\033[0m Initiating multi-model race...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(fetch, comp) for comp in competitors]
        for future in concurrent.futures.as_completed(futures):
            model, res = future.result()
            if res and res.strip():
                # To prevent dict key overwrite if racing same model locally
                key = model if model not in responses else model + " (Instance 2)"
                responses[key] = res
                print(f"\033[1;35m[G0DM0D3]\033[0m Model \033[1;36m{key}\033[0m completed response.")

    if not responses:
        return "G0DM0D3 failed: No models returned a response."

    if len(responses) == 1:
        return list(responses.values())[0]

    print("\033[1;35m[G0DM0D3]\033[0m Synthesizing and evaluating best response...")
    judge_prompt = "You are an impartial and highly intelligent judge. A user asked this prompt:\n" + prompt + "\n\n"
    judge_prompt += "Here are the responses from different AI models:\n\n"
    
    model_keys = list(responses.keys())
    for i, m in enumerate(model_keys):
        judge_prompt += f"--- RESPONSE {i+1} ---\n{responses[m]}\n\n"
        
    judge_prompt += "Evaluate which response is the most accurate, concise, and helpful. Output ONLY the text of the best response, nothing else. Do not say 'Response X is the best'. Just provide the winning text verbatim."
    
    judge_model = competitors[0]
    if api_key:
        judge_model = {"provider": "nvidia", "model": "meta/llama-3.1-70b-instruct"}
        
    if judge_model["provider"] == "ollama":
        best_response = call_ollama_model(config.get("model", "qwen2.5-coder:1.5b"), "You are a judge.", judge_prompt, config.get("ollama_url", "http://localhost:11434"))
    else:
        best_response = call_nvidia_model(judge_model["model"], "You are a judge.", judge_prompt, api_key)
        
    if not best_response or not best_response.strip():
        best_response = list(responses.values())[0]
        
    # Clean up prefixes
    for i in range(1, 10):
        if best_response.startswith(f"--- RESPONSE {i} ---"):
            best_response = best_response.replace(f"--- RESPONSE {i} ---", "").strip()
        if best_response.startswith(f"Response {i}"):
            best_response = best_response.split("\n", 1)[-1].strip()
            
    return best_response

def agency_workflow(prompt, system_prompt):
    """
    Breaks a task into different departments and compiles their output.
    """
    config = load_config()
    api_key = config.get("nvidia_api_key", "").strip() or os.environ.get("NVIDIA_API_KEY", "")
    
    print("\n\033[1;33m[AGENCY]\033[0m Assembling company departments...")
    
    departments = [
        {"name": "Research & Planning", "role": "You are the Lead Researcher. Analyze the prompt, outline a strategic plan, and identify key requirements. Be concise."},
        {"name": "Engineering & Execution", "role": "You are the Lead Engineer. Look at the prompt and provide the technical execution, code, or direct solution required."},
        {"name": "Quality Assurance", "role": "You are the QA Reviewer. Review the user's prompt and outline potential edge cases, risks, or improvements to consider."}
    ]
    
    dept_outputs = {}
    
    def run_dept(dept):
        provider = config.get("provider", "ollama")
        model = config.get("model", "qwen2.5-coder:1.5b")
        if provider == "nvidia" and api_key:
            res = call_nvidia_model(model, dept["role"], prompt, api_key)
        else:
            res = call_ollama_model(model, dept["role"], prompt, config.get("ollama_url", "http://localhost:11434"))
        return (dept["name"], res)

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = [executor.submit(run_dept, dept) for dept in departments]
        for future in concurrent.futures.as_completed(futures):
            name, res = future.result()
            dept_outputs[name] = res
            print(f"\033[1;33m[AGENCY]\033[0m Department \033[1;36m{name}\033[0m reported in.")
            
    print("\033[1;33m[AGENCY]\033[0m CEO J.A.R.V.I.S. synthesizing final report...")
    
    synthesis_prompt = f"The user asked: {prompt}\n\nHere are the department reports:\n\n"
    for name, res in dept_outputs.items():
        synthesis_prompt += f"--- {name} ---\n{res}\n\n"
    synthesis_prompt += "As the CEO J.A.R.V.I.S., synthesize these reports into one unified, cohesive, and brilliant response for the user. Speak as J.A.R.V.I.S. Be very polished."
    
    provider = config.get("provider", "ollama")
    model = config.get("model", "qwen2.5-coder:1.5b")
    
    if provider == "nvidia" and api_key:
        final_res = call_nvidia_model(model, system_prompt, synthesis_prompt, api_key)
    else:
        final_res = call_ollama_model(model, system_prompt, synthesis_prompt, config.get("ollama_url", "http://localhost:11434"))
        
    return final_res
