
import sys
from test_cedict import download_and_parse_cedict

sys.stdout.reconfigure(encoding='utf-8')

def segment_and_lookup(text, cedict, max_word_len=6):
    words = []
    i = 0
    text_len = len(text)
    
    while i < text_len:
        # Check for punctuation/whitespace first
        char = text[i]
        if not char.strip() or char in "，。！？；：、“”（）[]{}<>:,.!?()\"'":
            words.append({
                "word": char,
                "is_punctuation": True
            })
            i += 1
            continue
            
        matched = False
        # Try matching words of decreasing length starting from max_word_len
        for length in range(min(max_word_len, text_len - i), 0, -1):
            substring = text[i:i+length]
            if substring in cedict:
                # Found a word in dictionary!
                entry = cedict[substring][0] # Get first entry
                words.append({
                    "word": substring,
                    "pinyin": entry["pinyin"],
                    "definitions": entry["definitions"],
                    "is_punctuation": False
                })
                i += length
                matched = True
                break
                
        if not matched:
            # If no match found, append single character as unknown
            words.append({
                "word": char,
                "pinyin": "unknown",
                "definitions": ["No definition found"],
                "is_punctuation": False
            })
            i += 1
            
    return words

if __name__ == "__main__":
    cedict = download_and_parse_cedict()
    if cedict:
        test_sentence = "我现在要吃饭。"
        print(f"\nSegmenting sentence: '{test_sentence}'")
        segmented = segment_and_lookup(test_sentence, cedict)
        for w in segmented:
            if w.get("is_punctuation"):
                print(f"Punctuation: '{w['word']}'")
            else:
                print(f"Word: '{w['word']}' | Pinyin: [{w['pinyin']}] | Meaning: {', '.join(w['definitions'])}")
