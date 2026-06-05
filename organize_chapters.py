import os
import re
import shutil
import sys

# Reconfigure stdout to support UTF-8 printing
try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    manga_dir = os.path.join(script_dir, "仙王的日常生活")
    
    if not os.path.exists(manga_dir):
        print(f"Error: Manga directory not found at '{manga_dir}'")
        return

    # List all cbz files in the manga directory
    cbz_files = [f for f in os.listdir(manga_dir) if f.lower().endswith('.cbz')]
    
    if not cbz_files:
        print("No .cbz files found in the directory.")
        return
        
    print(f"Found {len(cbz_files)} .cbz files to process.")
    
    moved_count = 0
    for cbz_file in cbz_files:
        # Match chapter prefix (digits, periods, dashes) at the beginning of the filename
        # E.g., "001-1", "002", "145.5"
        match = re.match(r"^(\d+[\d\.\-]*)\s", cbz_file)
        if not match:
            print(f"Skipping {cbz_file} (no numerical prefix matching pattern)")
            continue
            
        prefix = match.group(1)
        chapter_dir_name = f"第{prefix}话"
        chapter_dir_path = os.path.join(manga_dir, chapter_dir_name)
        
        # Create folder if it doesn't exist
        if not os.path.exists(chapter_dir_path):
            os.makedirs(chapter_dir_path)
            
        src_path = os.path.join(manga_dir, cbz_file)
        dest_path = os.path.join(chapter_dir_path, cbz_file)
        
        print(f"Moving: '{cbz_file}' -> '{chapter_dir_name}/'")
        shutil.move(src_path, dest_path)
        moved_count += 1
        
    print(f"\nDone! Successfully organized {moved_count} chapters.")

if __name__ == "__main__":
    main()
