
import requests
import sys
import urllib.parse

sys.stdout.reconfigure(encoding='utf-8')

def test_google_translation():
    text = "现在几点了？"
    encoded_text = urllib.parse.quote(text)
    url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=zh-CN&tl=en&dt=t&q={encoded_text}"
    
    print(f"Translating: {text}")
    try:
        res = requests.get(url)
        print(f"Status: {res.status_code}")
        data = res.json()
        print(f"Full Response: {data}")
        # Google returns a nested list structure: [[[translation, original, ...], ...], ...]
        translation = "".join([part[0] for part in data[0] if part[0]])
        print(f"Translation: {translation}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_google_translation()
