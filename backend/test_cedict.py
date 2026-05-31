
import gzip
import urllib.request
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

def download_and_parse_cedict():
    local_gz = "backend/cedict_1_0_ts_utf-8_mdbg.txt.gz"
    local_txt = "backend/cedict_ts.u8"
    
    url = "https://www.mdbg.net/chinese/export/cedict/cedict_1_0_ts_utf-8_mdbg.txt.gz"
    
    if not os.path.exists(local_txt):
        print(f"Downloading CC-CEDICT from {url}...")
        try:
            # We must use a User-Agent because some servers block the default python urllib agent
            req = urllib.request.Request(
                url, 
                headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
            )
            with urllib.request.urlopen(req) as response:
                with open(local_gz, 'wb') as out_file:
                    out_file.write(response.read())
                    
            print("Downloaded. Unzipping...")
            with gzip.open(local_gz, 'rb') as f_in:
                with open(local_txt, 'wb') as f_out:
                    f_out.write(f_in.read())
            print("Unzipped successfully.")
            # Clean up the .gz file
            os.remove(local_gz)
        except Exception as e:
            print(f"Error downloading/unzipping CC-CEDICT: {e}")
            if os.path.exists(local_gz):
                os.remove(local_gz)
            return None
            
    print("Parsing CC-CEDICT dictionary...")
    cedict = {}
    
    try:
        with open(local_txt, 'r', encoding='utf-8') as f:
            for line in f:
                if line.startswith("#") or not line.strip():
                    continue
                # Line format: Traditional Simplified [pinyin] /defn1/defn2/
                parts = line.strip().split(" ")
                if len(parts) < 3:
                    continue
                
                trad = parts[0]
                simp = parts[1]
                
                # Reconstruct pinyin and definitions
                rest = " ".join(parts[2:])
                if "[" not in rest or "]" not in rest:
                    continue
                
                pinyin_start = rest.find("[") + 1
                pinyin_end = rest.find("]")
                pinyin = rest[pinyin_start:pinyin_end]
                
                def_start = rest.find("/") + 1
                def_end = rest.rfind("/")
                definitions_str = rest[def_start:def_end]
                definitions = definitions_str.split("/")
                
                entry = {
                    "traditional": trad,
                    "simplified": simp,
                    "pinyin": pinyin,
                    "definitions": [d.strip() for d in definitions if d.strip()]
                }
                
                # Store in lookup dict
                if simp not in cedict:
                    cedict[simp] = []
                cedict[simp].append(entry)
                
                if trad not in cedict:
                    cedict[trad] = []
                cedict[trad].append(entry)
                
        print(f"Successfully loaded {len(cedict)} dictionary entries.")
        return cedict
    except Exception as e:
        print(f"Error parsing CC-CEDICT: {e}")
        return None

if __name__ == "__main__":
    cedict = download_and_parse_cedict()
    if cedict:
        # Test word lookup
        word = "现在"
        if word in cedict:
            print(f"Lookup results for '{word}':")
            for entry in cedict[word]:
                print(f"  Pinyin: {entry['pinyin']}")
                print(f"  Definitions: {', '.join(entry['definitions'])}")
        else:
            print(f"'{word}' not found in CC-CEDICT.")
