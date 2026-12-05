import os
import cv2
import config
from warp import warp_paper

# Các chiều xoay sẽ thử: giữ nguyên, lộn ngược 180°, 90° thuận, 90° ngược
CAC_CHIEU_XOAY = [
    (None, "giữ nguyên"),
    (cv2.ROTATE_180, "xoay 180°"),
    (cv2.ROTATE_90_CLOCKWISE, "xoay 90° thuận"),
    (cv2.ROTATE_90_COUNTERCLOCKWISE, "xoay 90° ngược"),
]


def nan_phieu(img):
    """Thử lần lượt các chiều xoay, chiều nào tìm đủ 38 vạch định vị thì lấy chiều đó."""
    for chieu, ten in CAC_CHIEU_XOAY:
        thu = img if chieu is None else cv2.rotate(img, chieu)
        warped, info = warp_paper(thu)
        if warped is not None:
            info["chieu"] = ten
            return warped, info
    return None, "Không tìm đủ 38 vạch định vị ở mọi chiều xoay"


os.makedirs(config.OUTPUT_DIR, exist_ok=True)
files = sorted(f for f in os.listdir(config.INPUT_DIR)
               if f.lower().endswith(('.jpg', '.png', '.jpeg', '.bmp')))

print(f"Đang xử lý {len(files)} ảnh phiếu...")
loi = []

for filename in files:
    img_path = os.path.join(config.INPUT_DIR, filename)
    img = cv2.imread(img_path)
    if img is None:                                   # file hỏng hoặc đường dẫn có dấu
        print(f"⚠ {filename}: không đọc được ảnh")
        loi.append(filename)
        continue

    warped, info = nan_phieu(img)
    if warped is None:
        print(f"⚠ {filename}: {info}")
        loi.append(filename)
        continue

    # Luôn lưu dạng .jpg cho nhẹ, kể cả khi ảnh gốc là .bmp
    ten_goc = os.path.splitext(filename)[0]
    save_path = os.path.join(config.OUTPUT_DIR, f"warped_{ten_goc}.jpg")
    cv2.imwrite(save_path, warped)
    print(f"✓ {filename}: {info['chieu']}, nghiêng {info['goc_xoay']}°, "
          f"khớp {info['so_khung_khop']}/9 khung")

print(f"\nXong: {len(files) - len(loi)} phiếu thành công, {len(loi)} phiếu lỗi")
if loi:
    print("Phiếu lỗi:", ", ".join(loi))