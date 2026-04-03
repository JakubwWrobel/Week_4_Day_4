
from config.settings import settings
import requests
import json

def test():
    payload = {
        "apikey": settings.verify_api_key,
        "task": "filesystem",
        "answer": {
            "action": "help"
        }
    }
    response = requests.post(settings.verify_url, json=payload)
    if response.status_code == 200:
        with open("response.json", "w") as f:
            json.dump(response.json(), f, indent=4)
    else:
        print(f"Error: {response.status_code}")

if __name__ == "__main__":
    test()