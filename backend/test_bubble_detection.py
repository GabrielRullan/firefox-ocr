import cv2
import numpy as np
import os
import sys

# Ensure UTF-8 printing
sys.stdout.reconfigure(encoding='utf-8')

def test_detection():
    # Input path
    img_path = r"c:\Users\gabri\Documents\antigravity\OCR\example\第1话1 降临_710afc_reader\page_0005.webp"
    output_path = r"c:\Users\gabri\Documents\antigravity\OCR\example\bubble_debug_0005.png"
    
    if not os.path.exists(img_path):
        print(f"Error: Sample image not found at {img_path}")
        return
        
    try:
        with open(img_path, 'rb') as f:
            file_bytes = np.frombuffer(f.read(), dtype=np.uint8)
            img = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
    except Exception as e:
        print(f"Error: Failed to read file {img_path}: {e}")
        return
        
    if img is None:
        print(f"Error: Failed to decode image {img_path}")
        return
        
    print(f"Loaded image {img_path} of shape {img.shape}")
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    total_area = gray.shape[0] * gray.shape[1]
    
    # 1. Binarize to find white/light regions (speech bubbles are typically white)
    # We use a threshold of 220. Bubble interiors are white (255), text and outlines are black (0).
    _, thresh = cv2.threshold(gray, 220, 255, cv2.THRESH_BINARY)
    
    # Save binarized step for visual debugging
    binary_debug_path = r"c:\Users\gabri\Documents\antigravity\OCR\example\bubble_binary_step.png"
    try:
        _, closed_encoded = cv2.imencode('.png', thresh)
        with open(binary_debug_path, 'wb') as f:
            f.write(closed_encoded)
        print(f"Saved binary threshold debug image to {binary_debug_path}")
    except Exception as e:
        print(f"Failed to save binary step image: {e}")
    
    # 3. Find contours with CCOMP (two-level hierarchy: outer boundaries and holes)
    contours, hierarchy = cv2.findContours(thresh, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    print(f"Found {len(contours)} contours in CCOMP mode.")
    
    debug_img = img.copy()
    valid_count = 0
    
    # If hierarchy is empty, we have no contours
    if hierarchy is None:
        print("No contours/hierarchy found.")
        return
        
    hierarchy = hierarchy[0] # Flatten hierarchy list
    
    for idx, cnt in enumerate(contours):
        # We only want parent contours (contours that represent white boundaries, not the holes)
        # In RETR_CCOMP, a parent contour has hierarchy[idx][3] == -1 (no parent, meaning it's a top-level component)
        # or we check if it has holes. Actually, parent contours are the outer boundaries.
        if hierarchy[idx][3] != -1:
            continue
            
        x, y, w, h = cv2.boundingRect(cnt)
        area = cv2.contourArea(cnt)
        
        # Calculate aspect ratio and solidity
        aspect_ratio = float(w) / h if h > 0 else 0
        hull = cv2.convexHull(cnt)
        hull_area = cv2.contourArea(hull)
        solidity = float(area) / hull_area if hull_area > 0 else 0
        
        # Create a mask for this contour to check average intensity inside it
        mask = np.zeros(gray.shape, dtype=np.uint8)
        cv2.drawContours(mask, [cnt], -1, 255, -1)
        mean_intensity = cv2.mean(gray, mask=mask)[0]
        
        # Filter filters:
        # - Area: must be large enough to contain speech but not cover the whole page
        # - Aspect Ratio: should not be extremely thin (like panel borders)
        # - Solidity: speech bubbles are generally convex
        # - Mean intensity: interior should be light/white
        is_valid = (
            area > 800 and 
            area < 0.4 * total_area and
            0.25 < aspect_ratio < 4.0 and
            solidity > 0.8 and
            mean_intensity > 220
        )
        
        if is_valid:
            status = "VALID"
            print(f"Contour #{idx}: Box=({x},{y},{w},{h}), Area={area:.0f}, Solidity={solidity:.2f}, AspectRatio={aspect_ratio:.2f}, MeanIntensity={mean_intensity:.1f} -> {status}")
            
        if is_valid:
            valid_count += 1
            # Draw valid bounding boxes in bright red
            cv2.rectangle(debug_img, (x, y), (x + w, y + h), (0, 0, 255), 3)
            # Add label
            cv2.putText(debug_img, f"B#{valid_count}", (x, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
    

            
    try:
        _, debug_img_encoded = cv2.imencode('.png', debug_img)
        with open(output_path, 'wb') as f:
            f.write(debug_img_encoded)
        print(f"Saved bubble detection visual debug image to {output_path}")
    except Exception as e:
        print(f"Failed to save debug image: {e}")
    print(f"Successfully detected {valid_count} speech bubbles.")

if __name__ == "__main__":
    test_detection()
