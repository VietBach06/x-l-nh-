import cv2
import numpy as np
import config


# ---------- BƯỚC A: TÌM VẠCH ĐỊNH VỊ ----------
def find_marks(gray):
    """Tìm các vạch đen nhỏ hình chữ nhật dẹt (vạch định vị) trên ảnh xám."""
    h, w = gray.shape
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    # Mực thành trắng, giấy thành đen để findContours "nhìn thấy" vạch
    _, th = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    contours, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    marks = []
    for cnt in contours:
        x, y, cw, ch = cv2.boundingRect(cnt)
        if ch == 0:
            continue
        ratio = cw / ch                              # vạch dẹt: rộng gấp 1,8–5 lần cao
        fill = cv2.contourArea(cnt) / (cw * ch)      # vạch tô kín: > 70% hình chữ nhật bao
        rel_w = cw / w                               # rộng 0,8%–3% chiều rộng ảnh -> không phụ thuộc độ phân giải
        if 0.008 < rel_w < 0.03 and 1.8 < ratio < 5 and fill > 0.7:
            marks.append((x + cw / 2, y + ch / 2))   # lưu tâm vạch
    return marks


def right_column(marks, img_w):
    """Lấy đúng 38 vạch cột phải (SBD 10 + Phần I 11 + Phần II 5 + Phần III 12).
    Bỏ vạch ngang dòng tiêu đề và vạch góc dưới vì có phiếu có, có phiếu không."""
    col = sorted([m for m in marks if m[0] > 0.88 * img_w], key=lambda m: m[1])

    # Bỏ điểm trùng (vạch góc dưới-phải có thể bị đếm 2 lần)
    uniq = []
    for m in col:
        if not uniq or abs(m[1] - uniq[-1][1]) > 5:
            uniq.append(m)
    if len(uniq) < 10:
        return None

    # Chia nhóm: khoảng cách giữa 2 vạch > 1,5 lần khoảng cách thường thì sang nhóm mới
    gaps = np.diff([m[1] for m in uniq])
    normal_gap = np.median(gaps)
    groups, cur = [], [uniq[0]]
    for m, g in zip(uniq[1:], gaps):
        if g > 1.5 * normal_gap:
            groups.append(cur)
            cur = [m]
        else:
            cur.append(m)
    groups.append(cur)

    # Chỉ giữ nhóm từ 5 vạch trở lên -> tự loại vạch tiêu đề và vạch góc (nhóm 1 vạch)
    big = [g for g in groups if len(g) >= 5]
    if [len(g) for g in big] != config.MARK_GROUP_SIZES:
        return None                                  # sai cấu trúc -> báo lỗi, không đoán
    return np.float32([p for g in big for p in g])


# ---------- BƯỚC B: TÌM KHUNG BẢNG ----------
def find_boxes(gray):
    """Tìm các khung bảng lớn trên ảnh đã nắn sơ bộ."""
    _, th = cv2.threshold(cv2.GaussianBlur(gray, (3, 3), 0), 0, 255,
                          cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    contours, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        if 100 < w < 900 and 80 < h < 400:
            boxes.append((x, y, w, h))
    return boxes


def corners(b):
    x, y, w, h = b
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def match_boxes(boxes, tol=40):
    """Ghép mỗi khung chuẩn với khung tìm được gần nhất (lệch tâm < 40 px, kích thước lệch < 15%)."""
    src, dst = [], []
    for rb in config.BOX_DST:
        rcx, rcy = rb[0] + rb[2] / 2, rb[1] + rb[3] / 2
        best, best_d = None, 1e9
        for b in boxes:
            d = np.hypot(b[0] + b[2] / 2 - rcx, b[1] + b[3] / 2 - rcy)
            if d < best_d:
                best, best_d = b, d
        if best is not None and best_d < tol \
                and abs(best[2] - rb[2]) < 0.15 * rb[2] and abs(best[3] - rb[3]) < 0.15 * rb[3]:
            src += corners(best)
            dst += corners(rb)
    return np.float32(src), np.float32(dst)


# ---------- HÀM CHÍNH ----------
def warp_paper(image):
    """Nắn phiếu về ảnh chuẩn 1000x1400 qua 2 bước.
    Bước 1: dùng 38 vạch cột phải -> sửa xoay, tỉ lệ, vị trí (biến đổi đồng dạng).
    Bước 2: thêm 4 góc của 9 khung bảng -> sửa lệch tỉ lệ ngang/dọc (biến đổi affine).
    Trả về (ảnh_đã_nắn, thông_tin) hoặc (None, lý_do_lỗi)."""
    W, H = config.STANDARD_WIDTH, config.STANDARD_HEIGHT
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if gray.shape[1] > gray.shape[0]:                # ảnh nằm ngang -> chưa hỗ trợ ở bước này
        return None, "Ảnh nằm ngang, cần xoay trước"

    # Bước 1
    marks = right_column(find_marks(gray), gray.shape[1])
    if marks is None:
        return None, "Không tìm đủ 38 vạch định vị"
    dst_marks = np.float32(config.MARK_DST)
    M1, _ = cv2.estimateAffinePartial2D(marks, dst_marks, method=cv2.RANSAC, ransacReprojThreshold=3)
    if M1 is None:
        return None, "Không tính được phép nắn từ vạch định vị"
    coarse = cv2.warpAffine(gray, M1, (W, H), borderValue=255)

    # Bước 2
    box_src, box_dst = match_boxes(find_boxes(coarse))
    marks_c = cv2.transform(marks[None], M1)[0]      # vị trí vạch sau bước 1
    src = np.vstack([marks_c, box_src]) if len(box_src) else marks_c
    dst = np.vstack([dst_marks, box_dst]) if len(box_dst) else dst_marks
    M2, _ = cv2.estimateAffine2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=2)
    if M2 is None:                                   # bước tinh thất bại thì dùng kết quả bước sơ bộ
        M2 = np.float32([[1, 0, 0], [0, 1, 0]])

    # Gộp 2 phép biến đổi thành 1 để chỉ nội suy ảnh gốc 1 lần (ảnh nét hơn)
    M = (np.vstack([M2, [0, 0, 1]]) @ np.vstack([M1, [0, 0, 1]]))[:2]
    warped = cv2.warpAffine(image, M, (W, H), borderValue=(255, 255, 255))

    angle = np.degrees(np.arctan2(M1[1, 0], M1[0, 0]))
    info = {"goc_xoay": round(float(angle), 2), "so_khung_khop": len(box_src) // 4}
    return warped, info