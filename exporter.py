"""Xuất kết quả: file CSV tổng hợp (mở được bằng Excel), file JSON theo mẫu output.json
của đề bài, và ảnh kiểm tra từng phiếu.

Định dạng JSON (danh sách, mỗi phiếu một object):
  org   đường dẫn ảnh gốc;  out  đường dẫn ảnh kết quả đã đánh dấu
  warn  chuỗi các cảnh báo nối bằng "; ";  err  danh sách lỗi (không nắn được phiếu, ...)
  res.fc  Phần I, khóa "1".."40": danh sách chỉ số ô đã tô (0=A, 1=B, 2=C, 3=D); tô nhiều ô -> nhiều chỉ số
  res.tf  Phần II, khóa "1".."32" = câu 1 ý a, b, c, d, câu 2 ý a, ...: [0] = Đúng, [1] = Sai
  res.dg  Phần III, khóa "1".."6": chuỗi đáp số như thí sinh tô, vd "-0,5"
  sbd, mdt  số báo danh, mã đề thi
Phiếu lỗi vẫn có object: res đủ khóa nhưng rỗng, err ghi lý do.
"""
import csv
import json
import cv2
import config
import decoder
import grader

SO_CAU_FC, SO_Y_TF, SO_CAU_DG = 40, 32, 6

MAU = {
    decoder.CHAC: (0, 170, 0),
    decoder.MO: (0, 140, 255),
    decoder.NHIEU_O: (0, 0, 255),
    decoder.KHONG_CHAC: (255, 0, 255),
}


COT_DIEM = ["tong_diem", "diem_p1", "diem_p2", "diem_p3", "dung_p1", "dung_p2", "dung_p3"]


def cac_cot(so_cau_p1=40, so_cau_p2=8, so_cau_p3=6):
    return (["file", "sbd", "ma_de"] + COT_DIEM + ["chieu", "goc_xoay", "so_khung_khop"]
            + [f"P1_{i}" for i in range(1, so_cau_p1 + 1)]
            + [f"P2_{i}" for i in range(1, so_cau_p2 + 1)]
            + [f"P3_{i}" for i in range(1, so_cau_p3 + 1)]
            + ["so_canh_bao", "canh_bao"])


def dong_csv(ten_file, info, kq, diem=None):
    """Ghép thông tin nắn phiếu + kết quả giải mã (+ điểm nếu đã chấm) thành 1 dòng CSV."""
    diem = diem or {}
    return ([ten_file, kq["sbd"], kq["ma_de"]] + [diem.get(c, "") for c in COT_DIEM]
            + [info.get("chieu", ""), info.get("goc_xoay", ""), info.get("so_khung_khop", "")]
            + kq["phan1"] + kq["phan2"] + kq["phan3"]
            + [len(kq["canh_bao"]), "; ".join(kq["canh_bao"])])


def ghi_csv(duong_dan, cac_dong):
    """utf-8-sig để Excel hiển thị đúng tiếng Việt.
    Lưu ý: mở thẳng bằng Excel thì SBD '0123' sẽ hiện thành 123; muốn giữ số 0 đầu
    thì dùng Data > From Text/CSV và đặt cột sbd, ma_de kiểu Text."""
    with open(duong_dan, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(cac_cot())
        w.writerows(cac_dong)


def du_lieu_json(duong_dan_goc, duong_dan_ket_qua="", kq=None, loi=()):
    """Một object JSON theo mẫu output.json. kq = None khi phiếu lỗi (không nắn được, ...)."""
    fc = {str(i + 1): [] for i in range(SO_CAU_FC)}
    tf = {str(i + 1): [] for i in range(SO_Y_TF)}
    dg = {str(i + 1): "" for i in range(SO_CAU_DG)}
    if kq is not None:
        for i, chon in enumerate(kq["chi_so"]["fc"][:SO_CAU_FC]):
            fc[str(i + 1)] = [int(c) for c in chon]
        for i, chon in enumerate(kq["chi_so"]["tf"][:SO_Y_TF]):
            tf[str(i + 1)] = [int(c) for c in chon]
        for i, dap_so in enumerate(kq["phan3"][:SO_CAU_DG]):
            dg[str(i + 1)] = dap_so
    return {
        "org": duong_dan_goc.replace("\\", "/"),
        "out": duong_dan_ket_qua.replace("\\", "/"),
        "warn": "; ".join(kq["canh_bao"]) if kq else "",
        "err": list(loi),
        "res": {"fc": fc, "tf": tf, "dg": dg},
        "sbd": kq["sbd"] if kq else "",
        "mdt": kq["ma_de"] if kq else "",
    }


def ghi_json(duong_dan, cac_phieu):
    """Ghi danh sách object JSON (utf-8, giữ nguyên tiếng Việt)."""
    with open(duong_dan, "w", encoding="utf-8") as f:
        json.dump(cac_phieu, f, ensure_ascii=False, indent=4)


MAU_DAP_AN_DUNG = (255, 110, 0)  # Xanh dương (BGR): khung đáp án đúng khi thí sinh làm sai
MAU_SAI = (0, 0, 255)            # Đỏ (BGR): ô thí sinh tô sai so với đáp án


def _thong_tin_cham_anh(kq, dap_an):
    """Nếu có đáp án cho mã đề này, trả về (tap_tam_sai, vung_p3_sai, ds_khung_dap_an_dung).
    Nếu không có đáp án -> None."""
    if not dap_an or not kq.get("ma_de"):
        return None
    da = dap_an.get(grader.khoa_ma_de(kq["ma_de"]))
    if da is None:
        return None
    tam_p1 = kq.get("tam", {}).get("p1")
    tam_p2 = kq.get("tam", {}).get("p2")
    o_sai, p3_sai, khung_dung = set(), [], []

    for cau, (dung, _) in da[1].items():
        hs = kq["phan1"][cau - 1]
        if hs != dung:
            if hs in "ABCD" and tam_p1 is not None:
                c_hs = "ABCD".index(hs)
                o_sai.add((int(tam_p1[cau - 1][c_hs][0]), int(tam_p1[cau - 1][c_hs][1])))
            if dung in "ABCD":
                cot = "ABCD".index(dung)
                if tam_p1 is not None:
                    x, y = int(tam_p1[cau - 1][cot][0]), int(tam_p1[cau - 1][cot][1])
                else:
                    khoi, hang = divmod(cau - 1, 10)
                    x, y = int(round(config.P1_COLS_X[khoi][cot])), int(round(config.P1_ROWS_Y[hang]))
                khung_dung.append((x, y))

    for cau, (dung_chuan, _) in da[2].items():
        tra_loi = grader._chuan_hoa_p2(kq["phan2"][cau - 1])
        khoi, phu = divmod(cau - 1, 2)
        for y_idx, ch in enumerate(dung_chuan):
            ch_hs = tra_loi[y_idx] if y_idx < len(tra_loi) else ""
            if ch_hs != ch:
                if ch_hs in ("D", "S") and tam_p2 is not None:
                    o_hs = 0 if ch_hs == "D" else 1
                    o_sai.add((int(tam_p2[cau - 1][y_idx][o_hs][0]), int(tam_p2[cau - 1][y_idx][o_hs][1])))
                o_idx = 0 if ch == "D" else 1
                if tam_p2 is not None:
                    x, y = int(tam_p2[cau - 1][y_idx][o_idx][0]), int(tam_p2[cau - 1][y_idx][o_idx][1])
                else:
                    x = int(round(config.P2_COLS_X[khoi][phu * 2 + o_idx]))
                    y = int(round(config.P2_ROWS_Y[y_idx]))
                khung_dung.append((x, y))

    for cau, (dung, _) in da[3].items():
        if not grader._cung_dap_so(kq["phan3"][cau - 1], dung):
            cac_x = config.P3_COLS_X[cau - 1]
            p3_sai.append((cac_x[0] - 15, cac_x[-1] + 15))

    return o_sai, p3_sai, khung_dung


def ve_ket_qua(warped, kq, diem=None, dap_an=None):
    """Vẽ vòng tròn quanh các ô đã nhận / nghi ngờ:
    - Không có đáp án: xanh lá = rõ, cam = mờ, đỏ = tô nhiều, tím = không chắc.
    - Có đáp án: xanh lá = đúng, đỏ = tô sai / tô nhiều, khung xanh dương = đáp án đúng của câu sai."""
    anh = warped.copy()
    cham_anh = _thong_tin_cham_anh(kq, dap_an)
    o_sai, p3_sai, khung_dung = cham_anh if cham_anh is not None else (set(), [], [])

    for x, y, trang_thai in kq["danh_dau"]:
        mau = MAU[trang_thai]
        if cham_anh is not None and trang_thai == decoder.CHAC:
            la_p3_sai = y >= config.P3_MINUS_Y - 15 and any(x0 <= x <= x1 for x0, x1 in p3_sai)
            if (x, y) in o_sai or la_p3_sai:
                mau = MAU_SAI
        cv2.circle(anh, (x, y), 10, mau, 3, cv2.LINE_AA)

    r = 11
    for x, y in khung_dung:
        cv2.rectangle(anh, (x - r, y - r), (x + r, y + r), MAU_DAP_AN_DUNG, 3, cv2.LINE_AA)

    dong_dau = f"SBD {kq['sbd'] or '?'}  MA DE {kq['ma_de'] or '?'}"
    if diem:
        dong_dau += f"  DIEM {diem['tong_diem']}"
    cv2.putText(anh, dong_dau, (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2, cv2.LINE_AA)
    y_chu = 60
    if kq["canh_bao"]:
        cv2.putText(anh, f"{len(kq['canh_bao'])} canh bao - xem file CSV", (20, y_chu),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2, cv2.LINE_AA)
        y_chu += 26
    if cham_anh is not None:
        cv2.putText(anh, "Xanh la: dung | Do: sai | Khung xanh duong: dap an dung", (20, y_chu),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.52, MAU_DAP_AN_DUNG, 2, cv2.LINE_AA)
    return anh
