import os
import sys
import subprocess
import argparse
import re
import time

# Reconfigure stdout to support UTF-8 printing
sys.stdout.reconfigure(encoding='utf-8')

def main():
    parser = argparse.ArgumentParser(description="Batch OCR Runner for Comic Chapters")
    parser.add_argument("--single", help="Process only a single chapter directory name (e.g. 第22话)")
    parser.add_argument("--manga", default="驭灵师", help="Name of the manga folder under the workspace (default: 驭灵师)")
    args = parser.parse_args()
    
    script_dir = os.path.dirname(os.path.abspath(__file__))
    manga_dir = os.path.abspath(os.path.join(script_dir, "..", args.manga))
    cbz_ocr_script = os.path.join(script_dir, "cbz_ocr.py")
    
    if not os.path.exists(manga_dir):
        print(f"Error: Manga directory not found at '{manga_dir}'")
        sys.exit(1)
        
    # Discover chapter directories
    chapters = []
    for item in os.listdir(manga_dir):
        path = os.path.join(manga_dir, item)
        if os.path.isdir(path) and item.startswith("第") and item.endswith("话"):
            chapters.append(item)
            
    # Sort chapters numerically
    def get_num(name):
        nums = [int(x) for x in re.findall(r"\d+", name)]
        return nums if nums else [9999]
    chapters.sort(key=get_num)
    
    # Filter pending or single
    if args.single:
        if args.single not in chapters:
            print(f"Error: Specified chapter '{args.single}' not found under '{manga_dir}'")
            sys.exit(1)
        pending = [args.single]
        print(f"Running in SINGLE chapter mode for: {args.single}")
    else:
        pending = []
        for ch in chapters:
            ch_path = os.path.join(manga_dir, ch)
            index_path = os.path.join(ch_path, "index.html")
            if not os.path.exists(index_path):
                pending.append(ch)
        print(f"Found {len(pending)} pending chapters to process: {', '.join(pending)}")
        
    if not pending:
        print("No pending chapters to process. All done!")
        sys.exit(0)
        
    total_chapters = len(pending)
    start_time = time.time()
    
    success_count = 0
    failed_chapters = []
    
    for idx, ch in enumerate(pending):
        ch_path = os.path.join(manga_dir, ch)
        print("\n" + "="*80)
        print(f"[{idx+1}/{total_chapters}] STARTING PROCESS FOR CHAPTER: {ch}")
        print(f"Path: {ch_path}")
        print("="*80 + "\n")
        
        ch_start = time.time()
        
        # Build command: python cbz_ocr.py <input> --no-open
        # We use sys.executable to ensure we use the same Python interpreter/venv
        # If there's a .cbz or .zip file in the chapter directory, pass that as the input
        # and specify the chapter directory as output. Otherwise, run on the directory.
        cbz_files = [f for f in os.listdir(ch_path) if f.lower().endswith(('.cbz', '.zip'))]
        if cbz_files:
            input_path = os.path.join(ch_path, cbz_files[0])
            cmd = [sys.executable, cbz_ocr_script, input_path, "-o", ch_path, "--no-open"]
        else:
            cmd = [sys.executable, cbz_ocr_script, ch_path, "--no-open"]
        
        try:
            # We run it and let its stdout/stderr flow to console
            # cbz_ocr.py output will be visible in real-time
            result = subprocess.run(cmd, cwd=script_dir, check=True)
            ch_duration = time.time() - ch_start
            print(f"\n[SUCCESS] Completed {ch} in {ch_duration:.2f} seconds.")
            success_count += 1
        except subprocess.CalledProcessError as e:
            ch_duration = time.time() - ch_start
            print(f"\n[FAILED] Chapter {ch} failed with error after {ch_duration:.2f} seconds.")
            failed_chapters.append(ch)
        except Exception as e:
            ch_duration = time.time() - ch_start
            print(f"\n[ERROR] Unexpected error processing {ch}: {e}")
            failed_chapters.append(ch)
            
    total_duration = time.time() - start_time
    print("\n" + "#"*80)
    print("BATCH PROCESS SUMMARY")
    print(f"Total chapters attempted: {total_chapters}")
    print(f"Successfully processed:  {success_count}")
    print(f"Failed chapters:         {len(failed_chapters)}")
    if failed_chapters:
        print(f"List of failures:        {', '.join(failed_chapters)}")
    print(f"Total time elapsed:      {total_duration:.2f} seconds ({total_duration/60:.2f} minutes)")
    print("#"*80 + "\n")
    
    if failed_chapters:
        sys.exit(1)
    else:
        sys.exit(0)

if __name__ == "__main__":
    main()
