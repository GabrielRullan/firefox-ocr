import cv2
import numpy as np

def detect_bubbles(img):
    """
    Detects speech bubbles in a manga/manhua page image using OpenCV contour analysis.
    Returns a list of bounding boxes [(x, y, w, h), ...] sorted by size (largest first).
    """
    if img is None or img.size == 0:
        return []
        
    # Convert to grayscale
    if len(img.shape) == 3:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    else:
        gray = img
        
    h_img, w_img = gray.shape[:2]
    total_area = h_img * w_img
    
    # 1. Binarize to isolate white/light speech bubble interiors
    # Typical white speech bubbles have pixels > 220
    _, thresh = cv2.threshold(gray, 220, 255, cv2.THRESH_BINARY)
    
    # 2. Find contours using RETR_CCOMP (outer boundaries & holes)
    contours, hierarchy = cv2.findContours(thresh, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    
    if hierarchy is None:
        return []
        
    hierarchy = hierarchy[0]
    candidate_boxes = []
    
    for idx, cnt in enumerate(contours):
        # Only check parent outer contours (hierarchy[idx][3] == -1 in RETR_CCOMP)
        if hierarchy[idx][3] != -1:
            continue
            
        x, y, w, h = cv2.boundingRect(cnt)
        area = cv2.contourArea(cnt)
        
        # Calculate aspect ratio
        aspect_ratio = float(w) / h if h > 0 else 0
        
        # Calculate solidity
        hull = cv2.convexHull(cnt)
        hull_area = cv2.contourArea(hull)
        solidity = float(area) / hull_area if hull_area > 0 else 0
        
        # Create a mask for this contour to calculate average color intensity
        mask = np.zeros(gray.shape, dtype=np.uint8)
        cv2.drawContours(mask, [cnt], -1, 255, -1)
        mean_intensity = cv2.mean(gray, mask=mask)[0]
        
        # Filtering parameters:
        # - Area: must be large enough to hold text, but not cover the entire page
        # - Aspect Ratio: should not be extremely thin lines
        # - Solidity: bubbles are convex rounded shapes
        # - Mean intensity: bubble background must be white/very light
        if (area > 800 and 
            area < 0.4 * total_area and
            0.25 < aspect_ratio < 4.0 and
            solidity > 0.8 and
            mean_intensity > 220):
            candidate_boxes.append((x, y, w, h))
            
    # 3. Deduplicate nested or highly overlapping boxes
    # Sort candidate boxes by area descending
    candidate_boxes.sort(key=lambda b: b[2] * b[3], reverse=True)
    
    unique_boxes = []
    for box in candidate_boxes:
        x, y, w, h = box
        is_contained = False
        for u_box in unique_boxes:
            ux, uy, uw, uh = u_box
            # Check if current box is inside an already kept larger box
            if (x >= ux - 5 and y >= uy - 5 and 
                x + w <= ux + uw + 5 and y + h <= uy + uh + 5):
                is_contained = True
                break
        if not is_contained:
            unique_boxes.append(box)
            
    return unique_boxes

def find_bubble_at_point(img, px, py):
    """
    Finds the speech bubble containing a given click coordinate (px, py).
    If multiple bubbles contain the coordinate, returns the smallest one (most specific).
    """
    boxes = detect_bubbles(img)
    containing_bubbles = []
    
    for box in boxes:
        x, y, w, h = box
        if x <= px <= x + w and y <= py <= y + h:
            containing_bubbles.append(box)
            
    if not containing_bubbles:
        return None
        
    # Return the smallest bubble that contains the point (to get the most specific contour)
    containing_bubbles.sort(key=lambda b: b[2] * b[3])
    return containing_bubbles[0]
