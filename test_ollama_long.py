import requests
import time
import concurrent.futures

url = "http://localhost:11434/api/generate"
payload = {
    "model": "qwen2.5-coder:1.5b",
    "prompt": "write a code for a website what is full of animations and looks very advance",
    "stream": False
}

def fetch(i):
    start = time.time()
    try:
        response = requests.post(url, json=payload, timeout=40)
        return f"Req {i}: Time: {time.time() - start}, Status: {response.status_code}"
    except Exception as e:
        return f"Req {i}: Exception: {e}, Time: {time.time() - start}"

with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
    futures = [executor.submit(fetch, i) for i in range(3)]
    for f in concurrent.futures.as_completed(futures):
        print(f.result())
