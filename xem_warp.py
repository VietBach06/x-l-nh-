"""Chạy file này để XEM từng bước của warp.py trên 1 phiếu.
Kết quả lưu vào output/hoc_warp/ :
  A_cac_vach.jpg      - mọi vạch tìm được (chấm đỏ)
  B_38_vach.jpg       - 38 vạch cột phải, mỗi nhóm một màu, có đánh số
  C_buoc1.jpg         - ảnh sau bước 1 (chỉ xoay + phóng to đều + dịch)
  D_khung.jpg         - khung tìm được (xanh lá) so với khung chuẩn (xanh dương)
  E_ket_qua.jpg       - ảnh cuối sau bước 2
"""
import os
import cv2
import numpy as np
import config
from warp import find_marks, right_column, find_boxes, match_boxes

TEN_ANH = "PhieuQG.0148.jpg"          # đổi tên phiếu muốn xem
OUT = os.path.join(config.OUTPUT_DIR, "hoc_warp")
os.makedirs(OUT, exist_ok=True)

img = cv2.imread(os.path.join(config.INPUT_DIR, TEN_ANH))
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
W, H = config.STANDARD_WIDTH, config.STANDARD_HEIGHT
day = max(2, img.shape[1] // 400)      # độ dày nét vẽ theo cỡ ảnh

# ----- A: mọi vạch tìm được -----
marks = find_marks(gray)
a = img.copy()
for x, y in marks:
    cv2.circle(a, (int(x), int(y)), 4 * day, (0, 0, 255), -1)
cv2.imwrite(os.path.join(OUT, "A_cac_vach.jpg"), a)
print(f"A. Tìm được {len(marks)} vạch (kể cả vạch hàng dưới, vạch tiêu đề)")

# ----- B: 38 vạch cột phải -----
col = right_column(marks, gray.shape[1])
if col is None:
    print("B. KHÔNG lấy được 38 vạch -> warp sẽ báo lỗi")
    raise SystemExit
mau = [(255, 0, 0), (0, 160, 0), (0, 0, 255), (200, 0, 200)]   # SBD, P1, P2, P3
b = img.copy()
i = 0
for nhom, so in enumerate(config.MARK_GROUP_SIZES):
    for _ in range(so):
        x, y = col[i]
        cv2.circle(b, (int(x), int(y)), 5 * day, mau[nhom], -1)
        cv2.putText(b, str(i), (int(x) - 40 * day, int(y) + 4 * day),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5 * day, mau[nhom], day)
        i += 1
cv2.imwrite(os.path.join(OUT, "B_38_vach.jpg"), b)
print("B. Lấy đủ 38 vạch: xanh dương = SBD, xanh lá = Phần I, đỏ = Phần II, tím = Phần III")

# ----- C: bước 1, biến đổi đồng dạng -----
dst_marks = np.float32(config.MARK_DST)
M1, inl = cv2.estimateAffinePartial2D(col, dst_marks, method=cv2.RANSAC, ransacReprojThreshold=3)
goc = np.degrees(np.arctan2(M1[1, 0], M1[0, 0]))
ti_le = np.hypot(M1[0, 0], M1[1, 0])
print(f"C. Bước 1: xoay {goc:+.2f}°, phóng/thu {ti_le:.3f} lần, "
      f"dịch ({M1[0, 2]:.0f}, {M1[1, 2]:.0f}) px; RANSAC giữ {int(inl.sum())}/38 vạch")
print("   Ma trận M1 =\n", np.round(M1, 4))
coarse = cv2.warpAffine(img, M1, (W, H), borderValue=(255, 255, 255))
cv2.imwrite(os.path.join(OUT, "C_buoc1.jpg"), coarse)

# ----- D: khung tìm được so với khung chuẩn -----
cg = cv2.cvtColor(coarse, cv2.COLOR_BGR2GRAY)
box_src, box_dst = match_boxes(find_boxes(cg))
d = coarse.copy()
for (x, y, w, h) in config.BOX_DST:
    cv2.rectangle(d, (x, y), (x + w, y + h), (255, 0, 0), 2)          # chuẩn: xanh dương
for k in range(0, len(box_src), 4):
    p1, p3 = box_src[k], box_src[k + 2]
    cv2.rectangle(d, (int(p1[0]), int(p1[1])), (int(p3[0]), int(p3[1])), (0, 200, 0), 1)  # tìm được: xanh lá
cv2.imwrite(os.path.join(OUT, "D_khung.jpg"), d)
lech = np.hypot(*(box_src - box_dst).T).mean() if len(box_src) else 0
print(f"D. Khớp {len(box_src) // 4}/9 khung; góc khung lệch trung bình {lech:.1f} px so với chuẩn (trước bước 2)")

# ----- E: bước 2, affine -----
marks_c = cv2.transform(col[None], M1)[0]
src = np.vstack([marks_c, box_src])
dst = np.vstack([dst_marks, box_dst])
M2, _ = cv2.estimateAffine2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=2)
print("E. Ma trận M2 (bước 2, gần ma trận đơn vị vì chỉ chỉnh nhỏ) =\n", np.round(M2, 4))
M = (np.vstack([M2, [0, 0, 1]]) @ np.vstack([M1, [0, 0, 1]]))[:2]
out = cv2.warpAffine(img, M, (W, H), borderValue=(255, 255, 255))
sau = np.hypot(*(cv2.transform(box_src[None], M2)[0] - box_dst).T).mean()
print(f"   Sau bước 2, góc khung lệch trung bình còn {sau:.1f} px")
cv2.imwrite(os.path.join(OUT, "E_ket_qua.jpg"), out)
print(f"Xem ảnh trong: {OUT}")