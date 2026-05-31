import numpy as np
from paddleocr import PaddleOCR
ocr = PaddleOCR(use_textline_orientation=True, lang='ch', enable_mkldnn=False)
img = np.ones((100, 200, 3), dtype=np.uint8) * 255
import cv2
cv2.putText(img, "hello world", (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
# test ocr()
res_ocr = ocr.ocr(img)
print("ocr result:", res_ocr)
# test predict()
try:
    res_pred = ocr.predict(img)
    print("predict result type:", type(res_pred))
    for r in res_pred:
        print("predict r type:", type(r))
        print("predict r:", r)
except Exception as e:
    print("predict error:", e)
