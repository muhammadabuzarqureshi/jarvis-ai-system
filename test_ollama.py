import requests
import time

url = "http://localhost:11434/api/generate"
payload = {
    "model": "qwen2.5-coder:1.5b",
    "prompt": "You are a judge. Evaluate this.",
    "stream": False
}
start = time.time()
try:
    response = requests.post(url, json=payload, timeout=40)
    print("Time taken:", time.time() - start)
    print("Status:", response.status_code)
    print("Response:", response.json().get("response")[:100])
except Exception as e:
    print("Exception:", e)
