"""Nắn ảnh phiếu về ảnh chuẩn config.STANDARD_WIDTH x STANDARD_HEIGHT.

Tiền xử lý (preprocess.py: lọc trung vị + CLAHE) chỉ dùng ở đây, khi ảnh gốc không ghép được
vạch định vị (ảnh chụp tối, tương phản kém). Bước đo ô vẫn đọc ảnh gốc đã nắn vì các ngưỡng
quyết định ô tô được hiệu chỉnh trên độ tối thật; CLAHE sẽ làm lệch các ngưỡng đó.
"""
import cv2
import numpy as np
import config
import preprocess


def find_marks(gray):
    """Tìm các vạch đen nhỏ, đặc (vạch định vị) trên ảnh xám.
    Ngưỡng khá rộng (tỉ lệ cạnh 1–6, độ đặc > 0.6) vì ảnh quét độ phân giải thấp làm vạch
    Phần III gần như vuông; vạch lạ lọt vào sẽ bị loại ở bước chọn cột và ghép vạch."""
    w = gray.shape[1]
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    _, th = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    contours, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    marks = []
    for cnt in contours:
        (cx, cy), (rw, rh), _ = cv2.minAreaRect(cnt)
        dai, ngan = max(rw, rh), min(rw, rh)
        if ngan < 1:
            continue
        ratio = dai / ngan
        fill = cv2.contourArea(cnt) / (rw * rh)
        rel_w = (dai + 1) / w
        if 0.005 < rel_w < 0.03 and 1.0 < ratio < 6 and fill > 0.6:
            marks.append((cx, cy))
    return marks
    
def find_marks_thich_nghi(gray):
    """Tìm vạch định vị bằng ngưỡng thích nghi (dự phòng khi ảnh có bóng đổ / sáng không đều)."""
    w = gray.shape[1]
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    block = max(25, int(w * 0.03) | 1)
    th = cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, block, 12)
    contours, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    marks = []
    for cnt in contours:
        (cx, cy), (rw, rh), _ = cv2.minAreaRect(cnt)
        dai, ngan = max(rw, rh), min(rw, rh)
        if ngan < 1:
            continue
        ratio = dai / ngan
        fill = cv2.contourArea(cnt) / (rw * rh)
        rel_w = (dai + 1) / w
        if 0.005 < rel_w < 0.03 and 1.0 < ratio < 6 and fill > 0.6:
            marks.append((cx, cy))
    return marks

def _cot_ben_phai(marks, img_w):
    """Chọn các vạch nằm trên đường gần thẳng đứng ở phía phải nhất (chịu được ảnh nghiêng, có lề).
    Thử mọi cặp vạch cách nhau xa theo chiều dọc làm đường thẳng, lấy đường có nhiều vạch nằm sát nhất."""
    pts = np.array([m for m in marks if m[0] > 0.5 * img_w], dtype=np.float64).reshape(-1, 2)
    sai_so = 0.008 * img_w
    tot_nhat, diem_tot = np.zeros(len(pts), bool), (0, 0.0)
    for i in range(len(pts)):
        dy = pts[i + 1:, 1] - pts[i, 1]
        dx = pts[i + 1:, 0] - pts[i, 0]
        hop_le = np.abs(dy) >= 0.2 * img_w
        doc = np.divide(dx, dy, out=np.zeros_like(dx), where=hop_le)
        for d in doc[hop_le & (np.abs(doc) <= 0.15)]:
            tren = np.abs(pts[i, 0] + d * (pts[:, 1] - pts[i, 1]) - pts[:, 0]) < sai_so
            diem = (int(tren.sum()), float(pts[tren, 0].mean()))
            if diem > diem_tot:
                tot_nhat, diem_tot = tren, diem
    return [tuple(p) for p in pts[tot_nhat]]


def _nhom_theo_khoang_cach(ys):
    """Chia các vạch (đã sắp theo y) thành nhóm, ngắt nhóm ở khoảng trống > 1.5 lần khoảng cách thường."""
    if len(ys) < 2:
        return [list(range(len(ys)))]
    gaps = np.diff(ys)
    thuong = np.median(gaps)
    nhom, cur = [], [0]
    for i, g in enumerate(gaps, start=1):
        if g > 1.5 * thuong:
            nhom.append(cur)
            cur = [i]
        else:
            cur.append(i)
    nhom.append(cur)
    return nhom


def _ghep_1d(ys, dst_y, s, t, tol, a=0.0):
    """Ghép từng vạch tìm được (toạ độ ys) với vạch chuẩn gần nhất sau phép y -> a*y² + s*y + t
    (a = 0: tuyến tính; a != 0: bù méo phối cảnh, khoảng cách vạch tăng/giảm dần theo chiều dọc).
    Mỗi vạch chuẩn chỉ nhận 1 vạch. Trả về danh sách cặp (chỉ_số_vạch_tìm_được, chỉ_số_vạch_chuẩn)."""
    lech = np.abs((a * ys ** 2 + s * ys + t)[:, None] - dst_y[None, :])
    j = lech.argmin(axis=1)
    d = lech[np.arange(len(ys)), j]
    cap, da_dung = [], set()
    for i in np.argsort(d):
        if d[i] < tol and j[i] not in da_dung:
            cap.append((int(i), int(j[i])))
            da_dung.add(j[i])
    return cap


def ghep_vach(marks, img_w):
    """Ghép các vạch cột phải tìm được với vạch chuẩn config.MARK_DST (38 vạch: SBD 10, Phần I 11,
    Phần II 5, Phần III 12) theo vị trí dọc, không cần đủ cả 38 vạch (phiếu bị cắt, vạch bị che/mờ).
    Cách làm: thử mọi cách đặt 1 vạch tìm được vào 1 vạch chuẩn với vài tỉ lệ quanh tỉ lệ ước lượng
    từ khoảng cách vạch, giữ cách ghép được nhiều vạch nhất rồi tinh chỉnh bằng bình phương tối thiểu.
    Chỉ nhận khi đủ config.SO_VACH_TOI_THIEU vạch và gần như mọi vạch nằm trong vùng phủ đều khớp
    (nếu không thì đây là mẫu phiếu khác, ví dụ mẫu 120 câu).
    Trả về (vạch_nguồn (n,2), vạch_đích (n,2), None) hoặc (None, None, lý_do)."""
    col = sorted(_cot_ben_phai(marks, img_w), key=lambda m: m[1])
    uniq = []
    for m in col:
        if not uniq or abs(m[1] - uniq[-1][1]) > 5:
            uniq.append(m)
    if len(uniq) < config.SO_VACH_TOI_THIEU:
        return None, None, f"Chỉ thấy {len(uniq)} vạch định vị ở cột phải"

    ys = np.array([m[1] for m in uniq], dtype=np.float64)
    dst = np.float64(config.MARK_DST)
    dst_y = dst[:, 1]
    co_nhom = [len(g) for g in _nhom_theo_khoang_cach(ys) if len(g) >= 5]
    for mau, ten in config.MAU_PHIEU_KHAC:
        if co_nhom == mau:
            return None, None, f"Không đúng mẫu phiếu 2025 ({ten}, nhóm vạch {co_nhom})"

    khoang_chuan = float(np.median(np.diff(dst_y)))
    s0 = khoang_chuan / float(np.median(np.diff(ys)))
    tol = 0.3 * khoang_chuan
    dst_sx = np.sort(dst_y)
    ung_vien = []
    for s in s0 * np.linspace(0.85, 1.15, 13):
        v = (s * (ys[None, :] - ys[:, None]))[:, None, :] + dst_y[None, :, None]
        k = np.clip(np.searchsorted(dst_sx, v), 1, len(dst_sx) - 1)
        gan = np.minimum(np.abs(v - dst_sx[k - 1]), np.abs(v - dst_sx[k]))
        dem = (gan < tol).sum(axis=2)
        for i, a in zip(*np.unravel_index(np.argsort(dem, axis=None)[-3:], dem.shape)):
            ung_vien.append((int(dem[i, a]), s, float(dst_y[a] - s * ys[i])))
    tot = []
    for _, s, t in sorted(ung_vien, reverse=True)[:10]:
        cap = _ghep_1d(ys, dst_y, s, t, tol)
        if len(cap) > len(tot):
            tot = cap
    for _ in range(3):
        if len(tot) < 2:
            break
        A = np.column_stack([ys[[c[0] for c in tot]], np.ones(len(tot))])
        s, t = np.linalg.lstsq(A, dst_y[[c[1] for c in tot]], rcond=None)[0]
        tot = _ghep_1d(ys, dst_y, s, t, tol)
    # Ảnh chụp nghiêng (0015): phối cảnh làm khoảng cách vạch thay đổi dần từ trên xuống, phép tuyến
    # tính chỉ khớp được phần giữa. Thử thêm phép bậc 2, chỉ nhận khi ghép được nhiều vạch hơn.
    a = 0.0
    if len(tot) >= 6:
        bac2 = tot
        for _ in range(3):
            a2, s2, t2 = np.polyfit(ys[[c[0] for c in bac2]], dst_y[[c[1] for c in bac2]], 2)
            bac2 = _ghep_1d(ys, dst_y, s2, t2, tol, a2)
            if len(bac2) < 6:
                break
        if len(bac2) > len(tot):
            tot, a, s, t = bac2, a2, s2, t2

    if len(tot) < config.SO_VACH_TOI_THIEU:
        return None, None, f"Chỉ ghép được {len(tot)}/38 vạch định vị"
    y_phu = a * ys ** 2 + s * ys + t
    trong_vung = (y_phu > dst_y.min() - tol) & (y_phu < dst_y.max() + tol)
    if len(tot) < config.TI_LE_KHOP_TOI_THIEU * trong_vung.sum():
        return None, None, (f"Không đúng mẫu phiếu 2025 (chỉ {len(tot)}/{int(trong_vung.sum())} "
                            f"vạch khớp vị trí chuẩn, nhóm vạch {co_nhom})")
    tot.sort(key=lambda c: c[1])
    src = np.float32([uniq[c[0]] for c in tot])
    return src, np.float32(dst[[c[1] for c in tot]]), None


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


def find_boxes_duong_ke(gray, lam_mo=0):
    """Tìm khung bảng từ các đường kẻ dài, dùng khi find_boxes không đủ khung.
    find_boxes ngưỡng Otsu toàn ảnh nên hỏng khi vùng trả lời có nền xám (cả vùng dính thành
    một khối) hoặc nét kẻ mờ, đứt (khung vỡ thành nhiều mảnh). Ở đây: ngưỡng thích nghi cục bộ
    (nền xám đều không bị coi là nét), nối nét đứt rồi mở hình thái bằng nhân dài 40 px ngang/dọc
    để chỉ giữ đường kẻ (ô tô, chữ bị loại), sau đó lấy mọi đường bao (RETR_LIST) có kích thước khung.
    lam_mo: cỡ lọc trung vị trước khi lấy ngưỡng (0 = không lọc). Nền xám in chấm lưới (halftone)
    bị ngưỡng thích nghi bắt thành vô số nét nhỏ, nối lại thành lưới giả che mất khung thật
    (0003, 0004, 0008); lọc trung vị 5–7 px xoá chấm lưới mà vẫn giữ nét kẻ."""
    if lam_mo:
        gray = cv2.medianBlur(gray, lam_mo)
    th = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 25, 10)
    ke = np.zeros_like(th)
    for k_noi, k_mo in (((15, 1), (40, 1)), ((1, 15), (1, 40))):
        noi = cv2.morphologyEx(th, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, k_noi))
        ke |= cv2.morphologyEx(noi, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, k_mo))
    ke = cv2.dilate(ke, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(ke, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        if 100 < w < 900 and 80 < h < 400:
            boxes.append((x, y, w, h))
    return boxes


def corners(b):
    x, y, w, h = b
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def match_boxes(boxes, tol=40, sx=1.0):
    """Ghép mỗi khung chuẩn với khung tìm được gần nhất (lệch tâm < 40 px, kích thước lệch < 15%).
    sx: tỉ lệ ngang giả định của ảnh nắn sơ bộ so với chuẩn, tính quanh cột vạch định vị
    (khung chuẩn được co giãn theo sx trước khi so, còn toạ độ đích vẫn là khung chuẩn gốc)."""
    x0 = float(np.mean([m[0] for m in config.MARK_DST]))
    src, dst = [], []
    for rb in config.BOX_DST:
        rw = rb[2] * sx
        rcx, rcy = x0 + sx * (rb[0] - x0) + rw / 2, rb[1] + rb[3] / 2
        best, best_d = None, 1e9
        for b in boxes:
            d = np.hypot(b[0] + b[2] / 2 - rcx, b[1] + b[3] / 2 - rcy)
            if d < best_d:
                best, best_d = b, d
        if best is not None and best_d < tol \
                and abs(best[2] - rw) < 0.15 * rw and abs(best[3] - rb[3]) < 0.15 * rb[3]:
            src += corners(best)
            dst += corners(rb)
    return np.float32(src), np.float32(dst)


def match_boxes_co_gian(boxes):
    """Ghép khung khi ảnh có thể bị co giãn ngang khác dọc (ảnh scan/chụp lệch tỉ lệ).
    Vạch định vị chỉ nằm trên một cột dọc nên bước 1 không biết tỉ lệ ngang; lệch vài phần trăm
    đã đẩy các khung bên trái ra xa quá 40 px. Thử tỉ lệ ngang 0.85–1.15, lấy tỉ lệ ghép được nhiều
    khung nhất (bằng nhau thì lấy tỉ lệ gần 1 nhất)."""
    tot = match_boxes(boxes)
    for sx in sorted(np.linspace(0.85, 1.15, 31), key=lambda v: abs(v - 1)):
        thu = match_boxes(boxes, sx=sx)
        if len(thu[0]) > len(tot[0]):
            tot = thu
    return tot


def _affine_hop_ly(M2, giu, so_vach):
    """Bước 2 chỉ được chỉnh nhỏ: tỉ lệ ngang/dọc lệch < 15%, độ xiên < 0.1, và RANSAC phải giữ
    ít nhất 3 góc khung (vạch định vị thẳng hàng nên không tự xác định được tỉ lệ ngang).
    Khung ghép nhầm từng cho ma trận suy biến (tỉ lệ ngang 0.04–0.12), kéo cả phiếu thành một vệt
    (0002, 0021, 0044). Không đòi 8 góc: góc khung lệch vài px nên RANSAC 2 px chỉ giữ 3–7 góc
    dù ma trận đúng (0016, 0062, 0129)."""
    a = np.asarray(M2)[:, :2]
    so_goc_giu = int(np.count_nonzero(giu[so_vach:])) if giu is not None else 0
    return (abs(a[0, 0] - 1) < 0.15 and abs(a[1, 1] - 1) < 0.15
            and abs(a[0, 1]) < 0.1 and abs(a[1, 0]) < 0.1 and so_goc_giu >= 3)


def net_in(gray):
    """Nét in mảnh của phiếu (black-hat, nhân config.ECC_NHAN_NET = 7 px): nền xám, chấm lưới, bóng
    đổ bị trừ đi, chỉ còn nét kẻ, chữ in, vòng ô. Ô tô kín (đường kính ~15 px > nhân) gần như biến mất:
    ô tô khác nhau giữa các phiếu, để lại sẽ kéo ECC lệch (vùng mã đề 0033). Chuẩn hoá về [0, 1].
    Dùng cho cả ảnh mẫu (tao_mau.py) lẫn ảnh cần tinh chỉnh nên hai bên luôn cùng một kiểu."""
    g = cv2.medianBlur(gray, 3)
    k = config.ECC_NHAN_NET
    bh = cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    bh = bh.astype(np.float32)
    return np.clip(bh / max(float(np.percentile(bh, 99.5)), 1.0), 0, 1)


_MAU = {}


def _anh_mau():
    """Ảnh mẫu nét in (config.FILE_MAU_PHIEU, float32 [0, 1]); None nếu không có file."""
    if "mau" not in _MAU:
        try:  # imdecode thay cho imread: đường dẫn có dấu tiếng Việt trên Windows
            mau = cv2.imdecode(np.fromfile(config.FILE_MAU_PHIEU, np.uint8), cv2.IMREAD_GRAYSCALE)
        except OSError:
            mau = None
        if mau is not None and mau.shape != (config.STANDARD_HEIGHT, config.STANDARD_WIDTH):
            mau = None
        _MAU["mau"] = None if mau is None else mau.astype(np.float32) / 255.0
    return _MAU["mau"]


# (tỉ lệ thu nhỏ, sigma làm mờ, số vòng lặp): mức thô 1/4 làm mờ mạnh chỉ thấy các khối bảng/chữ
# nên không khoá nhầm sang hàng/cột ô bên cạnh (lưới ô lặp tuần hoàn); mức 1/2 khớp tới từng vòng ô.
_MUC_ECC = ((0.25, 2.0, 50), (0.5, 1.0, 30))


def tinh_chinh_ecc(warped_gray, vung_anh):
    """Tinh chỉnh ảnh đã nắn bằng ECC (phép chiếu phối cảnh, homography) so với ảnh mẫu thật
    (trung vị nét in của các phiếu nắn tốt, xem tao_mau.py).
    Bù phần phép affine ở bước 1–2 không làm được: méo phối cảnh của ảnh chụp điện thoại (0015,
    0028, 0044) và lệch tỉ lệ ngang khi không khớp được khung bảng (nền xám chấm lưới: 0003,
    0004, 0008), là những trường hợp trước đây nắn "thành công" nhưng đọc lệch ô.
    Trả về (W, độ_tương_quan): W (3x3) đưa toạ độ chuẩn -> toạ độ ảnh đã nắn, hoặc (None, lý_do)
    khi không có ảnh mẫu / không hội tụ / kết quả bất thường (giữ nguyên kết quả nắn cũ)."""
    mau_goc = _anh_mau()
    if mau_goc is None:
        return None, "không có ảnh mẫu"
    net = net_in(warped_gray)
    mask = np.ones(net.shape, np.uint8) if vung_anh is None else (vung_anh > 0).astype(np.uint8)
    W_ = np.eye(3, dtype=np.float64)
    truoc = None
    for ti_le, sigma, so_vong in _MUC_ECC:
        S = np.diag([ti_le, ti_le, 1.0])
        k = int(6 * sigma) | 1
        nho = cv2.GaussianBlur(cv2.resize(net, None, fx=ti_le, fy=ti_le, interpolation=cv2.INTER_AREA),
                               (k, k), sigma)
        mau = cv2.GaussianBlur(cv2.resize(mau_goc, None, fx=ti_le, fy=ti_le, interpolation=cv2.INTER_AREA),
                               (k, k), sigma)
        m = cv2.resize(mask, (nho.shape[1], nho.shape[0]), interpolation=cv2.INTER_NEAREST)
        Ws = (S @ W_ @ np.linalg.inv(S)).astype(np.float32)
        try:
            if ti_le == _MUC_ECC[-1][0]:  # mốc so sánh: ảnh chưa tinh chỉnh, ở mức tinh
                truoc = cv2.computeECC(mau, nho, m)
            sau, Ws = cv2.findTransformECC(mau, nho, Ws, cv2.MOTION_HOMOGRAPHY,
                                           (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, so_vong, 1e-4), m, 1)
        except cv2.error:
            return None, "ECC không hội tụ"
        W_ = np.linalg.inv(S) @ Ws.astype(np.float64) @ S
    # Kiểm tra ở mức tinh: độ tương quan phải tăng và đủ cao, các góc phiếu không bị kéo quá xa
    # (phiếu bị cắt mất nhiều như 0113 cho độ tương quan ~0.3 -> bỏ, giữ kết quả cũ).
    goc = np.float64([[0, 0], [config.STANDARD_WIDTH, 0],
                      [config.STANDARD_WIDTH, config.STANDARD_HEIGHT], [0, config.STANDARD_HEIGHT]])
    lech = np.abs(cv2.perspectiveTransform(goc[None], W_)[0] - goc).max()
    if lech > config.ECC_LECH_TOI_DA:
        return None, f"ECC lệch quá xa ({lech:.0f} px)"
    if sau < config.ECC_TUONG_QUAN_TOI_THIEU or sau < truoc:
        return None, f"ECC tương quan thấp ({truoc:.2f} -> {sau:.2f})"
    return W_, float(sau)


def cac_vung_cuc_bo():
    """Các khối ô tinh chỉnh riêng (x0, y0, x1, y1) theo toạ độ chuẩn: tách riêng SBD, mã đề,
    4 bảng Phần I, 4 bảng Phần II, 6 cột câu Phần III."""
    le = 15
    vung = [
        (min(config.SBD_COLS_X) - le, min(config.SBD_ROWS_Y) - le,
         max(config.SBD_COLS_X) + le, max(config.SBD_ROWS_Y) + le),
        (min(config.MA_DE_COLS_X) - le, min(config.SBD_ROWS_Y) - le,
         max(config.MA_DE_COLS_X) + le, max(config.SBD_ROWS_Y) + le),
    ]
    vung += [(x, y, x + w, y + h) for x, y, w, h in config.BOX_DST[:8]]
    x, y, w, h = config.BOX_DST[8]
    vung += [(x + i * w / 6, y, x + (i + 1) * w / 6, y + h) for i in range(6)]
    return vung


def tinh_chinh_cuc_bo(warped_gray, vung_anh):
    """Dò thêm độ dịch riêng cho từng khối ô bằng ECC tịnh tiến so với ảnh mẫu."""
    mau_goc = _anh_mau()
    if mau_goc is None:
        return []
    net = cv2.GaussianBlur(net_in(warped_gray), (5, 5), 1.0)
    mau_mo = cv2.GaussianBlur(mau_goc, (5, 5), 1.0)
    mask = np.ones(net.shape, np.uint8) if vung_anh is None else (vung_anh > 0).astype(np.uint8)
    H, W = net.shape
    le, kq = 18, []
    for x0, y0, x1, y1 in cac_vung_cuc_bo():
        a, b = max(int(x0) - le, 0), max(int(y0) - le, 0)
        c, d = min(int(x1) + le, W), min(int(y1) + le, H)
        mau, anh, m = mau_mo[b:d, a:c], net[b:d, a:c], mask[b:d, a:c]
        if m.mean() < 0.6:
            continue
        Wt = np.eye(2, 3, dtype=np.float32)
        try:
            truoc = cv2.computeECC(mau, anh, m)
            sau, Wt = cv2.findTransformECC(mau, anh, Wt, cv2.MOTION_TRANSLATION,
                                           (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 1e-3), m, 1)
        except cv2.error:
            continue
        dx, dy = float(Wt[0, 2]), float(Wt[1, 2])
        if np.hypot(dx, dy) <= config.LECH_CUC_BO_TOI_DA and sau > truoc:
            kq.append((x0, y0, x1, y1, dx, dy))
    return kq

def warp_paper(image, debug=False):
    """Nắn phiếu về ảnh chuẩn 1000x1400 qua 4 bước.
    Bước 1: dùng 38 vạch cột phải -> sửa xoay, tỉ lệ, vị trí (biến đổi đồng dạng).
    Bước 2: thêm 4 góc của 9 khung bảng -> sửa lệch tỉ lệ ngang/dọc (biến đổi affine).
    Bước 3: ECC với ảnh mẫu -> sửa méo phối cảnh, lệch còn sót (homography, tinh_chinh_ecc).
    Bước 4: độ dịch riêng từng khối ô (tinh_chinh_cuc_bo) -> info["lech_cuc_bo"] cho detector.
    Bước 3–4 tắt được bằng config.TINH_CHINH_ECC (biến môi trường OMR_ECC=0).
    Trả về (ảnh_đã_nắn, thông_tin) hoặc (None, lý_do_lỗi).
    debug=True: thông_tin có thêm khóa "chi_tiet" chứa các bước trung gian (xem_warp.py dùng)."""
    W, H = config.STANDARD_WIDTH, config.STANDARD_HEIGHT
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if gray.shape[1] > gray.shape[0]:
        return None, "Ảnh nằm ngang, cần xoay trước"

    tien_xu_ly = False
    all_marks = find_marks(gray)
    marks, dst_marks, ly_do = ghep_vach(all_marks, gray.shape[1])
    if marks is None and not ly_do.startswith("Không đúng mẫu"):
        all_marks3 = find_marks_thich_nghi(gray)
        marks3, dst3, ly_do3 = ghep_vach(all_marks3, gray.shape[1])
        if marks3 is not None:
            all_marks, marks, dst_marks, tien_xu_ly = all_marks3, marks3, dst3, True
    if marks is None and not ly_do.startswith("Không đúng mẫu"):
        _, tang_cuong = preprocess.preprocess_image(image)
        all_marks2 = find_marks(tang_cuong)
        marks2, dst2, ly_do2 = ghep_vach(all_marks2, gray.shape[1])
        if marks2 is not None:
            all_marks, marks, dst_marks, tien_xu_ly = all_marks2, marks2, dst2, True
        elif ly_do2.startswith("Không đúng mẫu"):
            ly_do = ly_do2
    if marks is None:
        return None, ly_do
    M1, inliers = cv2.estimateAffinePartial2D(marks, dst_marks, method=cv2.RANSAC, ransacReprojThreshold=3)
    if M1 is None:
        return None, "Không tính được phép nắn từ vạch định vị"
    coarse = cv2.warpAffine(gray, M1, (W, H), borderValue=255)

    marks_c = cv2.transform(marks[None], M1)[0]
    khung_thuong = find_boxes(coarse)
    ung_vien = [match_boxes(khung_thuong)]
    if len(ung_vien[0][0]) < 32:
        ung_vien.append(match_boxes_co_gian(khung_thuong))
        ung_vien += [match_boxes_co_gian(find_boxes_duong_ke(coarse, k)) for k in (0, 5, 7)]
    M2, box_src, box_dst, giu_tot = None, ung_vien[0][0][:0], ung_vien[0][1][:0], 0
    for src_k, dst_k in ung_vien:
        if len(src_k) < 8:
            continue
        M, giu = cv2.estimateAffine2D(np.vstack([marks_c, src_k]), np.vstack([dst_marks, dst_k]),
                                      method=cv2.RANSAC, ransacReprojThreshold=2)
        so_giu = int(np.count_nonzero(giu[len(marks_c):])) if M is not None else 0
        if M is not None and _affine_hop_ly(M, giu, len(marks_c)) and so_giu > 1.25 * giu_tot:
            M2, box_src, box_dst, giu_tot = M, src_k, dst_k, so_giu
    if M2 is None:
        M2 = np.float64([[1, 0, 0], [0, 1, 0]])

    M = np.vstack([M2, [0, 0, 1]]) @ np.vstack([M1, [0, 0, 1]])
    vung_anh = cv2.warpPerspective(np.full(gray.shape, 255, np.uint8), M, (W, H),
                                   flags=cv2.INTER_NEAREST, borderValue=0)
    W_ecc, ecc = None, "tắt"
    if config.TINH_CHINH_ECC:
        W_ecc, ecc = tinh_chinh_ecc(cv2.warpPerspective(gray, M, (W, H), borderValue=255), vung_anh)
        if W_ecc is not None:
            M = np.linalg.inv(W_ecc) @ M
            vung_anh = cv2.warpPerspective(np.full(gray.shape, 255, np.uint8), M, (W, H),
                                           flags=cv2.INTER_NEAREST, borderValue=0)
    warped = cv2.warpPerspective(image, M, (W, H), borderValue=(255, 255, 255))

    angle = np.degrees(np.arctan2(M1[1, 0], M1[0, 0]))
    so_vach = len(marks)
    info = {"goc_xoay": round(float(angle), 2), "so_khung_khop": len(box_src) // 4,
            "so_vach_khop": so_vach, "tien_xu_ly": tien_xu_ly, "vung_anh": vung_anh, "canh_bao_nan": [],
            "tinh_chinh_ecc": ecc,
            "lech_cuc_bo": tinh_chinh_cuc_bo(cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY), vung_anh)
            if config.TINH_CHINH_ECC else []}
    if so_vach < len(config.MARK_DST):
        info["canh_bao_nan"].append(f"Chỉ khớp {so_vach}/{len(config.MARK_DST)} vạch định vị: "
                                    "phiếu có thể bị cắt, che hoặc mờ một phần")
    if len(box_src) < 8 and W_ecc is None:  # ECC đạt thì phiếu đã căn theo ảnh mẫu, khung không còn cần
        info["canh_bao_nan"].append(f"Chỉ khớp {len(box_src) // 4}/9 khung bảng: độ chính xác nắn có thể giảm")
    if debug:
        info["chi_tiet"] = {
            "tat_ca_vach": all_marks, "vach_cot_phai": marks, "vach_chuan": dst_marks, "M1": M1,
            "so_vach_ransac": int(inliers.sum()), "box_src": box_src, "box_dst": box_dst, "M2": M2, "M": M,
        }
    return warped, info
