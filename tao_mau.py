"""Tạo ảnh mẫu nét in config.FILE_MAU_PHIEU (mau_phieu.png) cho bước tinh chỉnh ECC trong warp.py.

Chạy:  python tao_mau.py                 (dùng ảnh trong config.INPUT_DIR)
       python tao_mau.py D:\\anh_phieu

Cách làm: nắn mọi ảnh với ECC TẮT, chỉ giữ các phiếu nắn chắc chắn đúng (khớp đủ 38 vạch, 9/9 khung,
tối đa 3 cảnh báo), lấy nét in (warp.net_in) của từng phiếu rồi lấy TRUNG VỊ theo từng điểm ảnh:
chữ, khung, vòng ô in sẵn giống nhau ở mọi phiếu nên được giữ, còn ô tô / chữ viết tay khác nhau
giữa các phiếu nên bị loại. Cần ít nhất 10 phiếu tốt; chạy lại khi đổi mẫu phiếu hoặc toạ độ chuẩn.
"""
import os
import sys

import cv2
import numpy as np

import config

config.TINH_CHINH_ECC = False  # phải đặt trước khi nắn: mẫu được tạo từ kết quả nắn không dùng ECC

import decoder  # noqa: E402
import detector  # noqa: E402
import warp  # noqa: E402
from image_io import doc_anh, ghi_anh  # noqa: E402
from main import liet_ke_anh, nan_phieu  # noqa: E402

SO_PHIEU_TOI_THIEU = 10


def main(argv):
    thu_muc = argv[0] if argv else config.INPUT_DIR
    files = liet_ke_anh(thu_muc, bo_qua=[config.OUTPUT_DIR])
    cac_net = []
    for f in files:
        img = doc_anh(os.path.join(thu_muc, f))
        if img is None:
            continue
        warped, info = nan_phieu(img)
        if warped is None or info["so_vach_khop"] < len(config.MARK_DST) or info["so_khung_khop"] < 9:
            continue
        kq = decoder.giai_ma(detector.do_cac_o(warped, info.get("vung_anh"), info.get("lech_cuc_bo")))
        if len(info["canh_bao_nan"]) + len(kq["canh_bao"]) > 3:
            continue
        cac_net.append(warp.net_in(cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY)))
        print(f"  dùng {f}")
    if len(cac_net) < SO_PHIEU_TOI_THIEU:
        print(f"Chỉ có {len(cac_net)} phiếu nắn tốt, cần ít nhất {SO_PHIEU_TOI_THIEU}: không tạo ảnh mẫu.")
        return 1
    mau = np.median(np.stack(cac_net), axis=0)
    mau = (np.clip(mau / max(float(mau.max()), 1e-6), 0, 1) * 255).astype(np.uint8)
    ghi_anh(config.FILE_MAU_PHIEU, mau)
    print(f"Đã tạo {config.FILE_MAU_PHIEU} từ {len(cac_net)} phiếu.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
