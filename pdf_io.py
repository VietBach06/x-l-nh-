"""Đọc và tách file PDF nhiều trang thành ảnh phiếu (OpenCV BGR) để chấm hàng loạt.

Dùng pypdfium2 (nhẹ, không cần cài Poppler, không cần Pillow, hỗ trợ đường dẫn tiếng Việt).
"""
import os
from image_io import ghi_anh

try:
    import pypdfium2 as pdfium
except ImportError:
    pdfium = None


def co_ho_tro_pdf():
    """Trả về True nếu đã cài thư viện đọc PDF (pypdfium2)."""
    return pdfium is not None


def doc_trang_pdf(duong_dan_pdf, dpi=200):
    """Sinh lần lượt (so_trang_1_indexed, anh_bgr) cho từng trang trong file PDF.
    Đọc qua bytes nên an toàn với đường dẫn có dấu tiếng Việt trên Windows."""
    if pdfium is None:
        raise RuntimeError("Chưa cài thư viện đọc PDF. Hãy chạy: pip install pypdfium2")
    with open(duong_dan_pdf, "rb") as f:
        du_lieu = f.read()
    doc = pdfium.PdfDocument(du_lieu)
    ti_le = dpi / 72.0
    try:
        for idx in range(len(doc)):
            trang = doc[idx]
            try:
                bmp = trang.render(scale=ti_le)
                arr = bmp.to_numpy()
                if arr.ndim == 3 and arr.shape[2] == 4:
                    arr = arr[:, :, :3]
                yield idx + 1, arr.copy()
            finally:
                trang.close()
    finally:
        doc.close()


def tach_pdf_ra_thu_muc(cac_file_pdf, thu_muc_dich, dpi=200, in_ra=print):
    """Tách 1 hoặc nhiều file PDF thành ảnh .jpg lưu vào thu_muc_dich.
    Trả về danh sách tên file tương đối (trong thu_muc_dich) theo đúng thứ tự trang."""
    os.makedirs(thu_muc_dich, exist_ok=True)
    ds_file, da_dung = [], set()
    for duong_dan in cac_file_pdf:
        ten_goc = os.path.splitext(os.path.basename(duong_dan))[0]
        dem = 0
        for so_trang, anh in doc_trang_pdf(duong_dan, dpi=dpi):
            ten = f"{ten_goc}_trang_{so_trang:03d}.jpg"
            goc_thu = ten
            lan = 2
            while os.path.normcase(ten) in da_dung:
                ten = f"{ten_goc}_{lan}_trang_{so_trang:03d}.jpg"
                lan += 1
            da_dung.add(os.path.normcase(ten))
            ghi_anh(os.path.join(thu_muc_dich, ten), anh)
            ds_file.append(ten)
            dem += 1
        in_ra(f"PDF '{os.path.basename(duong_dan)}': tách được {dem} trang ({dpi} DPI)")
    return ds_file
