"""Kiểm tra warp trên toàn bộ bộ ảnh test.
Khác bản cũ:
  1. Không đếm trùng ảnh (trên Windows "*.jpg" và "*.JPG" khớp cùng một file).
  2. Thử 4 chiều xoay giống main.py, ghi rõ chiều nào nắn được.
  3. Với ảnh lỗi: in số vạch / số nhóm tìm được và lưu ảnh chẩn đoán
     (xanh lá = vạch thuộc cột phải, đỏ = vạch khác) để biết vì sao lỗi.
"""
import os
import glob

import cv2
import numpy as np

import config
import warp

INPUT_DIR = r"C:\Users\2525\Desktop\file test xla"
OUTPUT_DIR = "debug_warp"
DIR_IT_KHUNG = os.path.join(OUTPUT_DIR, "khop_it_khung")
DIR_LOI = os.path.join(OUTPUT_DIR, "loi_chan_doan")
DIR_MAU = os.path.join(OUTPUT_DIR, "mau_kiem_tra")
for d in (DIR_IT_KHUNG, DIR_LOI, DIR_MAU):
    os.makedirs(d, exist_ok=True)

CAC_CHIEU = [(None, "0°"), (cv2.ROTATE_180, "180°"),
             (cv2.ROTATE_90_CLOCKWISE, "90° thuận"), (cv2.ROTATE_90_COUNTERCLOCKWISE, "90° ngược")]


def doc(path):
    return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)


def ghi(path, img):
    cv2.imencode(".jpg", img)[1].tofile(path)


def nan(img):
    """Thử 4 chiều xoay giống main.py."""
    info = None
    for chieu, ten in CAC_CHIEU:
        thu = img if chieu is None else cv2.rotate(img, chieu)
        if thu.shape[1] > thu.shape[0]:          # ảnh ngang thì warp_paper từ chối, bỏ qua chiều này
            continue
        warped, info = warp.warp_paper(thu)
        if warped is not None:
            info["chieu"] = ten
            return warped, info
    return None, info


def cot_phai(marks, w):
    """Tìm cột vạch bên phải bằng RANSAC (độc lập với warp.py để chẩn đoán)."""
    pts = np.float32([m for m in marks if m[0] > 0.7 * w])
    if len(pts) < 3:
        return pts
    rng = np.random.default_rng(0)
    best = np.zeros(len(pts), bool)
    for _ in range(300):
        i, j = rng.choice(len(pts), 2, replace=False)
        d = pts[j] - pts[i]
        n = np.linalg.norm(d)
        if n < 1 or abs(d[1]) / n < 0.85:
            continue
        nor = np.array([-d[1], d[0]]) / n
        inl = np.abs((pts - pts[i]) @ nor) < 0.006 * w
        if inl.sum() > best.sum():
            best = inl
    col = pts[best]
    return col[np.argsort(col[:, 1])]


def chan_doan(img, ten_file):
    """Đếm vạch, chia nhóm như right_column, lưu ảnh có đánh dấu vạch."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    marks = warp.find_marks(gray)
    col = cot_phai(marks, w)
    nhom = []
    if len(col) >= 3:
        gaps = np.linalg.norm(np.diff(col, axis=0), axis=1)
        med = np.median(gaps)
        nhom = [1]
        for g in gaps:
            if g > 1.5 * med:
                nhom.append(1)
            else:
                nhom[-1] += 1
    vis = img.copy()
    r = max(6, w // 150)
    for m in marks:
        cv2.circle(vis, (int(m[0]), int(m[1])), r, (0, 0, 255), 2)
    for m in col:
        cv2.circle(vis, (int(m[0]), int(m[1])), r + 4, (0, 200, 0), 3)
    cv2.putText(vis, f"vach={len(marks)} cot={len(col)} nhom={nhom}", (20, 50),
                cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 0, 0), 3)
    ghi(os.path.join(DIR_LOI, f"loi_{os.path.splitext(ten_file)[0]}.jpg"),
        cv2.resize(vis, None, fx=0.5, fy=0.5))
    return len(marks), len(col), nhom


# Quét ảnh, KHÔNG trùng (Windows không phân biệt hoa thường)
paths = {}
for p in glob.glob(os.path.join(INPUT_DIR, "**", "*"), recursive=True):
    if p.lower().endswith((".jpg", ".jpeg", ".png", ".bmp")):
        paths[os.path.normcase(os.path.abspath(p))] = p
image_paths = sorted(paths.values())

thanh_cong, that_bai, it_khung, xoay_khac = [], [], [], []
gray_list = []
print(f"Tìm thấy {len(image_paths)} ảnh (đã loại trùng). Bắt đầu kiểm tra...\n")

for idx, path in enumerate(image_paths):
    f = os.path.basename(path)
    img = doc(path)
    if img is None:
        that_bai.append((f, "không đọc được file", None))
        continue
    warped, info = nan(img)
    if warped is None:
        cd = chan_doan(img, f)
        that_bai.append((f, info, cd))
        print(f"[LỖI] {f:<22} {info}  | vạch={cd[0]} cột={cd[1]} nhóm={cd[2]}")
        continue
    thanh_cong.append(f)
    if info["chieu"] != "0°":
        xoay_khac.append((f, info["chieu"]))
    gray_list.append(cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY))
    dbg = warped.copy()
    for (x, y, bw, bh) in config.BOX_DST:
        cv2.rectangle(dbg, (x, y), (x + bw, y + bh), (0, 0, 255), 2)
    for (x, y) in config.MARK_DST:
        cv2.circle(dbg, (int(x), int(y)), 7, (0, 200, 0), 2)
    if info["so_khung_khop"] < 7:
        it_khung.append((f, info))
        ghi(os.path.join(DIR_IT_KHUNG, f"check_{f}.jpg"), dbg)
    elif len(thanh_cong) <= 20:
        ghi(os.path.join(DIR_MAU, f"check_{f}.jpg"), dbg)

print("\n" + "=" * 60)
print(f"TỔNG SỐ ẢNH        : {len(image_paths)}")
print(f"THÀNH CÔNG         : {len(thanh_cong)}  (trong đó {len(xoay_khac)} ảnh phải xoay mới nắn được)")
print(f"THẤT BẠI           : {len(that_bai)}")
print(f"KHỚP < 7/9 KHUNG   : {len(it_khung)}")
print("=" * 60)
if xoay_khac:
    print("\nẢnh nắn được sau khi xoay:", ", ".join(f"{a} ({b})" for a, b in xoay_khac))
if it_khung:
    print("\nẢnh khớp dưới 7 khung (debug_warp/khop_it_khung/):")
    for f, inf in it_khung:
        print(f"  - {f}: nghiêng {inf['goc_xoay']}°, khớp {inf['so_khung_khop']}/9")
if that_bai:
    print("\nẢnh lỗi -> xem ảnh chẩn đoán trong debug_warp/loi_chan_doan/")
if gray_list:
    avg = np.mean(gray_list, axis=0).astype(np.uint8)
    ghi(os.path.join(OUTPUT_DIR, "_ANH_CHONG_MO.jpg"), avg)
    print(f"\n-> Ảnh chồng mờ {len(gray_list)} phiếu: {OUTPUT_DIR}/_ANH_CHONG_MO.jpg "
          "(nét kẻ sắc = nắn khớp; nét nhòe/đúp = có phiếu lệch)")