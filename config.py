# ===== ĐƯỜNG DẪN =====
INPUT_DIR = r"C:\Users\2525\Desktop\fileanh"         # thư mục chứa ảnh phiếu đầu vào
OUTPUT_DIR = r"C:\Users\2525\Desktop\omr\output"     # thư mục xuất kết quả

# ===== KÍCH THƯỚC ẢNH CHUẨN SAU KHI NẮN =====
STANDARD_WIDTH = 1000
STANDARD_HEIGHT = 1400

# ===== THAM SỐ TIỀN XỬ LÝ (dùng cho detector sau này) =====
CLAHE_CLIP_LIMIT = 2.0
CLAHE_GRID_SIZE = (8, 8)
BLUR_KERNEL = (5, 5)

# ===== VẠCH ĐỊNH VỊ =====
# Đo từ phiếu mẫu PhieuQG.0145 (phiếu thẳng nhất), quy về ảnh chuẩn rộng 1000 px.
# Số vạch ở cột phải theo từng nhóm: SBD, Phần I, Phần II, Phần III
MARK_GROUP_SIZES = [10, 11, 5, 12]

# Tọa độ (x, y) chuẩn của 38 vạch cột phải, từ trên xuống
MARK_DST = [
    # SBD / mã đề (10 vạch, hàng 0 -> 9)
    (942.3, 193.0), (942.3, 219.5), (942.1, 246.3), (942.1, 273.1), (941.8, 299.4),
    (941.8, 325.7), (941.8, 352.2), (941.8, 378.5), (941.8, 404.7), (941.8, 431.2),
    # Phần I (11 vạch)
    (941.8, 509.7), (941.8, 536.3), (941.8, 559.0), (941.8, 581.2), (941.8, 604.8),
    (941.8, 627.0), (941.8, 650.0), (941.8, 672.7), (941.8, 696.3), (941.8, 718.7),
    (941.5, 741.5),
    # Phần II (5 vạch)
    (941.8, 837.8), (941.8, 860.6), (941.8, 883.9), (941.8, 906.6), (941.8, 928.0),
    # Phần III (12 vạch)
    (941.8, 1050.6), (941.8, 1074.2), (941.8, 1097.7), (941.8, 1120.7), (941.8, 1143.2),
    (941.8, 1165.7), (941.8, 1186.2), (941.8, 1209.3), (941.8, 1231.7), (941.8, 1254.2),
    (941.8, 1276.1), (941.8, 1299.9),
]

# ===== KHUNG BẢNG CHUẨN =====
# (x, y, rộng, cao): 4 khung Phần I, 4 khung Phần II, 1 khung Phần III.
# Không dùng khung tiêu đề vì chữ ký hay đè ra ngoài khung.
BOX_DST = [
    (75, 498, 185, 258), (288, 497, 185, 259), (502, 497, 185, 258), (716, 496, 185, 258),
    (77, 788, 185, 152), (289, 788, 184, 151), (502, 787, 185, 151), (716, 787, 185, 151),
    (76, 976, 821, 345),
]