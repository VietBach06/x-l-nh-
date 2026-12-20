"""Giao diện cửa sổ để chấm phiếu, không cần gõ lệnh.
Chạy: python app.py
  1. Chọn file đáp án nếu muốn tính điểm (không bắt buộc) và thư mục kết quả
  2. Bấm "Chấm cả thư mục" (mọi ảnh trong thư mục ảnh, kể cả thư mục con)
     hoặc "Chọn ảnh lẻ và chấm..." (một hoặc vài ảnh)
  3. Bấm một dòng trong bảng để xem ảnh kiểm tra ở khung bên phải; bấm đúp để mở ảnh cỡ lớn
  4. "Mở CSV" / "Mở JSON" / "Mở thư mục kết quả" để xem file đã lưu
Dòng vàng = phiếu có cảnh báo cần xem lại, dòng đỏ = phiếu lỗi (không đọc được, sai mẫu...).
Dùng tkinter có sẵn trong Python; ảnh xem trước được OpenCV thu nhỏ và mã hoá PNG nên không cần Pillow.
"""
import base64
import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import cv2

import config
import grader
from image_io import doc_anh
from main import DUOI_ANH, cham_anh_le, cham_thu_muc

CAO_XEM_TRUOC = 560


def mo_file(duong_dan):
    """Mở file/thư mục bằng chương trình mặc định của Windows."""
    if os.path.exists(duong_dan):
        os.startfile(duong_dan)
    else:
        messagebox.showwarning("Không thấy", duong_dan)


def anh_tk_tu_mang(anh, ti_le):
    """Thu phóng mảng ảnh BGR theo ti_le, trả về tk.PhotoImage (None nếu lỗi)."""
    if anh is None:
        return None
    h, w = anh.shape[:2]
    mw, mh = max(1, int(w * ti_le)), max(1, int(h * ti_le))
    noi_suy = cv2.INTER_AREA if ti_le < 1.0 else cv2.INTER_LINEAR
    nho = cv2.resize(anh, (mw, mh), interpolation=noi_suy)
    ok, png = cv2.imencode(".png", nho)
    return tk.PhotoImage(data=base64.b64encode(png.tobytes())) if ok else None


class UngDung(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Chấm phiếu trắc nghiệm THPT 2025")
        self.geometry("1280x760")
        self.hang_doi = queue.Queue()
        self.ket_qua = {}
        self.ds_ket_qua = []
        self.ds_loi = []
        self.dap_an_hien_tai = None
        self.dang_cham = False
        self.anh_dang_xem = None
        self.anh_goc_xem = None
        self.duong_dan_anh_xem = None
        self.ti_le_zoom = None  # None = tự vừa khung
        self._hen_ve_anh = None
        self.chi_xem_sai = tk.BooleanVar(value=False)
        self.bo_loc = tk.StringVar(value="tat_ca")

        self.thu_muc_vao = tk.StringVar(value=config.INPUT_DIR)
        self.thu_muc_ra = tk.StringVar(value=config.OUTPUT_DIR)
        self.file_dap_an = tk.StringVar(
            value=config.DAP_AN_MAC_DINH if os.path.isfile(config.DAP_AN_MAC_DINH) else "")
        self.da_nan = tk.BooleanVar(value=False)

        self._tao_khung_chon()
        self._tao_thong_ke()
        giua = ttk.PanedWindow(self, orient="horizontal")
        giua.pack(fill="both", expand=True, padx=8)
        giua.add(self._tao_bang(giua), weight=3)
        giua.add(self._tao_xem_truoc(giua), weight=2)
        self._tao_nhat_ky()
        self.after(100, self._doc_hang_doi)

    def _dong_chon(self, khung, hang, nhan, bien, chon_thu_muc):
        ttk.Label(khung, text=nhan).grid(row=hang, column=0, sticky="w", padx=4, pady=2)
        ttk.Entry(khung, textvariable=bien).grid(row=hang, column=1, sticky="ew", padx=4)

        def chon():
            if chon_thu_muc:
                p = filedialog.askdirectory(initialdir=bien.get() or config.BASE_DIR)
            else:
                p = filedialog.askopenfilename(filetypes=[("CSV", "*.csv"), ("Tất cả", "*.*")])
            if p:
                bien.set(p)
        ttk.Button(khung, text="Chọn...", command=chon).grid(row=hang, column=2, padx=4)

    def _tao_khung_chon(self):
        khung = ttk.Frame(self, padding=8)
        khung.pack(fill="x")
        khung.columnconfigure(1, weight=1)
        self._dong_chon(khung, 0, "Thư mục ảnh phiếu:", self.thu_muc_vao, True)
        self._dong_chon(khung, 1, "File đáp án (không bắt buộc):", self.file_dap_an, False)
        self._dong_chon(khung, 2, "Thư mục kết quả:", self.thu_muc_ra, True)

        nut = ttk.Frame(khung)
        nut.grid(row=3, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.nut_cham = ttk.Button(nut, text="Chấm cả thư mục", command=self._cham_thu_muc)
        self.nut_cham.pack(side="left")
        self.nut_anh_le = ttk.Button(nut, text="Chọn ảnh lẻ và chấm...", command=self._cham_anh_le)
        self.nut_anh_le.pack(side="left", padx=6)
        ttk.Checkbutton(nut, text="Ảnh đã nắn sẵn (warped_*.jpg)", variable=self.da_nan).pack(side="left", padx=6)
        ttk.Separator(nut, orient="vertical").pack(side="left", fill="y", padx=8)
        ra = self.thu_muc_ra
        ttk.Button(nut, text="Mở CSV",
                   command=lambda: mo_file(os.path.join(ra.get(), "ket_qua.csv"))).pack(side="left")
        ttk.Button(nut, text="Mở JSON",
                   command=lambda: mo_file(os.path.join(ra.get(), "output.json"))).pack(side="left", padx=6)
        ttk.Button(nut, text="Mở thư mục kết quả", command=lambda: mo_file(ra.get())).pack(side="left")
        ttk.Button(nut, text="Mở đáp án",
                   command=lambda: mo_file(self.file_dap_an.get().strip())).pack(side="left", padx=(6, 0))

    def _tao_thong_ke(self):
        khung = ttk.Frame(self, padding=(12, 0, 12, 6))
        khung.pack(fill="x")
        self.nhan_thong_ke = ttk.Label(khung, text="Sẵn sàng — chọn thư mục hoặc ảnh lẻ để chấm")
        self.nhan_thong_ke.pack(side="left")
        loc = ttk.Frame(khung)
        loc.pack(side="right")
        ttk.Label(loc, text="Lọc:").pack(side="left", padx=(0, 4))
        for gia_tri, nhan in (("tat_ca", "Tất cả"), ("canh_bao", "Có cảnh báo"), ("loi", "Phiếu lỗi")):
            ttk.Radiobutton(loc, text=nhan, value=gia_tri, variable=self.bo_loc,
                            command=self._loc_bang).pack(side="left", padx=3)

    def _tao_bang(self, cha):
        khung = ttk.Frame(cha)
        cot = ("file", "sbd", "ma_de", "diem", "p1", "p2", "p3", "canh_bao")
        tieu_de = ("File", "SBD", "Mã đề", "Điểm", "P.I đúng", "P.II đúng", "P.III đúng", "Cảnh báo / lỗi")
        rong = (190, 70, 55, 50, 60, 65, 70, 300)
        self.bang = ttk.Treeview(khung, columns=cot, show="headings")
        for c, t, w in zip(cot, tieu_de, rong):
            self.bang.heading(c, text=t)
            self.bang.column(c, width=w, anchor="w" if c in ("file", "canh_bao") else "center")
        self.bang.tag_configure("canh_bao", background="#fff2cc")
        self.bang.tag_configure("loi", background="#f8cbad")
        cuon = ttk.Scrollbar(khung, orient="vertical", command=self.bang.yview)
        self.bang.configure(yscrollcommand=cuon.set)
        self.bang.pack(side="left", fill="both", expand=True)
        cuon.pack(side="right", fill="y")
        self.bang.bind("<<TreeviewSelect>>", self._xem_truoc)
        self.bang.bind("<Double-1>", self._mo_anh_kiem_tra)
        return khung

    def _tao_xem_truoc(self, cha):
        so_tay = ttk.Notebook(cha)

        tab_anh = ttk.Frame(so_tay, padding=4)
        thanh_zoom = ttk.Frame(tab_anh)
        thanh_zoom.pack(fill="x", pady=(0, 4))
        ttk.Button(thanh_zoom, text="Vừa khung", width=10, command=lambda: self._dat_zoom(None)).pack(side="left")
        ttk.Button(thanh_zoom, text="−", width=3, command=lambda: self._buoc_zoom(-0.2)).pack(side="left", padx=(4, 2))
        ttk.Button(thanh_zoom, text="100%", width=6, command=lambda: self._dat_zoom(1.0)).pack(side="left", padx=2)
        ttk.Button(thanh_zoom, text="+", width=3, command=lambda: self._buoc_zoom(0.2)).pack(side="left", padx=(2, 6))
        self.nhan_zoom = ttk.Label(thanh_zoom, text="Vừa khung")
        self.nhan_zoom.pack(side="left")
        ttk.Button(thanh_zoom, text="Mở ảnh lớn", command=lambda: self._mo_anh_kiem_tra(None)).pack(side="right")

        khung_cv = ttk.Frame(tab_anh)
        khung_cv.pack(fill="both", expand=True)
        self.khung_anh = tk.Canvas(khung_cv, highlightthickness=0, bg="#f0f0f0")
        cuon_y = ttk.Scrollbar(khung_cv, orient="vertical", command=self.khung_anh.yview)
        cuon_x = ttk.Scrollbar(khung_cv, orient="horizontal", command=self.khung_anh.xview)
        self.khung_anh.configure(yscrollcommand=cuon_y.set, xscrollcommand=cuon_x.set)
        self.khung_anh.grid(row=0, column=0, sticky="nsew")
        cuon_y.grid(row=0, column=1, sticky="ns")
        cuon_x.grid(row=1, column=0, sticky="ew")
        khung_cv.rowconfigure(0, weight=1)
        khung_cv.columnconfigure(0, weight=1)
        self.khung_anh.bind("<Configure>", self._khi_doi_co_anh)
        self.khung_anh.bind("<ButtonPress-1>", lambda e: self.khung_anh.scan_mark(e.x, e.y))
        self.khung_anh.bind("<B1-Motion>", lambda e: self.khung_anh.scan_dragto(e.x, e.y, gain=1))
        self.khung_anh.bind("<MouseWheel>", self._khi_cuon_anh)
        self._ve_chu_khung_anh("Chưa có ảnh")
        so_tay.add(tab_anh, text="Ảnh kiểm tra")

        tab_ct = ttk.Frame(so_tay, padding=4)
        dau = ttk.Frame(tab_ct)
        dau.pack(fill="x", pady=(0, 4))
        self.nhan_chi_tiet = ttk.Label(dau, text="Chọn một thí sinh ở bảng bên trái")
        self.nhan_chi_tiet.pack(side="left", fill="x", expand=True)
        ttk.Checkbutton(dau, text="Chỉ xem câu sai", variable=self.chi_xem_sai,
                        command=self._cap_nhat_chi_tiet).pack(side="right")

        khung_bang = ttk.Frame(tab_ct)
        khung_bang.pack(fill="both", expand=True)
        cot = ("cau", "hs", "dap_an", "kq", "diem")
        tieu_de = ("Câu", "HS tô", "Đáp án", "Kết quả", "Điểm")
        rong = (75, 65, 65, 95, 50)
        self.bang_chi_tiet = ttk.Treeview(khung_bang, columns=cot, show="headings")
        for c, t, w in zip(cot, tieu_de, rong):
            self.bang_chi_tiet.heading(c, text=t)
            self.bang_chi_tiet.column(c, width=w, anchor="center")
        self.bang_chi_tiet.tag_configure("dung", background="#e2efda")
        self.bang_chi_tiet.tag_configure("mot_phan", background="#fff2cc")
        self.bang_chi_tiet.tag_configure("sai", background="#fce4d6")
        cuon = ttk.Scrollbar(khung_bang, orient="vertical", command=self.bang_chi_tiet.yview)
        self.bang_chi_tiet.configure(yscrollcommand=cuon.set)
        self.bang_chi_tiet.pack(side="left", fill="both", expand=True)
        cuon.pack(side="right", fill="y")
        so_tay.add(tab_ct, text="Chi tiết từng câu")
        return so_tay

    def _tao_nhat_ky(self):
        khung = ttk.LabelFrame(self, text="Nhật ký", padding=4)
        khung.pack(fill="x", padx=8, pady=(4, 8))
        self.nhat_ky = tk.Text(khung, height=4, wrap="word", state="disabled")
        self.nhat_ky.pack(fill="both", expand=True)

    def _ghi(self, dong):
        self.nhat_ky.configure(state="normal")
        self.nhat_ky.insert("end", dong + "\n")
        self.nhat_ky.see("end")
        self.nhat_ky.configure(state="disabled")

    def _chuan_bi(self):
        """Đọc đáp án, xoá kết quả cũ. Trả về (True, đáp_án | None) hoặc (False, None) nếu lỗi."""
        if self.dang_cham:
            return False, None
        dap_an = None
        if self.file_dap_an.get().strip():
            try:
                dap_an = grader.doc_dap_an(self.file_dap_an.get().strip())
            except (OSError, ValueError) as e:
                messagebox.showerror("Lỗi file đáp án", str(e))
                return False, None
        self.bang.delete(*self.bang.get_children())
        self.ket_qua.clear()
        self.ds_ket_qua = []
        self.ds_loi = []
        self.dap_an_hien_tai = dap_an
        self.anh_dang_xem = None
        self.anh_goc_xem = None
        self.duong_dan_anh_xem = None
        self._ve_chu_khung_anh("Chưa có ảnh")
        self.bang_chi_tiet.delete(*self.bang_chi_tiet.get_children())
        self.nhan_chi_tiet.configure(text="Chọn một thí sinh ở bảng bên trái")
        self.nhan_thong_ke.configure(text="Đang chấm phiếu...")
        self.nhat_ky.configure(state="normal")
        self.nhat_ky.delete("1.0", "end")
        self.nhat_ky.configure(state="disabled")
        if dap_an:
            self._ghi(f"Dùng đáp án: {self.file_dap_an.get()} ({len(dap_an)} mã đề)")
        else:
            self._ghi("Không có file đáp án -> chỉ đọc phiếu, không tính điểm")
        return True, dap_an

    def _chay(self, ham, *tham_so):
        self.dang_cham = True
        self.nut_cham.configure(state="disabled", text="Đang chấm...")
        self.nut_anh_le.configure(state="disabled")
        threading.Thread(target=self._luong_cham, args=(ham,) + tham_so, daemon=True).start()

    def _cham_thu_muc(self):
        ok, dap_an = self._chuan_bi()
        if ok:
            self._chay(cham_thu_muc, self.thu_muc_vao.get(), self.thu_muc_ra.get(), self.da_nan.get(), dap_an)

    def _cham_anh_le(self):
        if self.dang_cham:
            return
        mau = " ".join(f"*{d} *{d.upper()}" for d in DUOI_ANH)
        cac_file = filedialog.askopenfilenames(title="Chọn ảnh phiếu", initialdir=self.thu_muc_vao.get(),
                                               filetypes=[("Ảnh phiếu", mau), ("Tất cả", "*.*")])
        if not cac_file:
            return
        ok, dap_an = self._chuan_bi()
        if ok:
            self._chay(cham_anh_le, list(cac_file), self.thu_muc_ra.get(), self.da_nan.get(), dap_an)

    def _luong_cham(self, ham, *tham_so):
        """Chạy ở luồng riêng để cửa sổ không bị treo; chỉ gửi dữ liệu qua hàng đợi."""
        try:
            ket_qua, loi, _ = ham(*tham_so, in_ra=lambda s: self.hang_doi.put(("log", s)))
            self.hang_doi.put(("xong", (ket_qua, loi)))
        except Exception as e:
            self.hang_doi.put(("loi", f"{type(e).__name__}: {e}"))

    def _doc_hang_doi(self):
        try:
            while True:
                loai, du_lieu = self.hang_doi.get_nowait()
                if loai == "log":
                    self._ghi(du_lieu)
                elif loai == "xong":
                    self._hien_ket_qua(*du_lieu)
                    self._ket_thuc()
                else:
                    self._ghi(f"LỖI: {du_lieu}")
                    messagebox.showerror("Lỗi", du_lieu)
                    self._ket_thuc()
        except queue.Empty:
            pass
        self.after(100, self._doc_hang_doi)

    def _ket_thuc(self):
        self.dang_cham = False
        self.nut_cham.configure(state="normal", text="Chấm cả thư mục")
        self.nut_anh_le.configure(state="normal")

    def _hien_ket_qua(self, ket_qua, loi):
        self.ds_ket_qua = ket_qua
        self.ds_loi = loi
        self._cap_nhat_thong_ke(ket_qua, loi)
        self._loc_bang()

    def _loc_bang(self):
        self.bang.delete(*self.bang.get_children())
        self.ket_qua.clear()
        che_do = self.bo_loc.get()
        if che_do in ("tat_ca", "canh_bao"):
            for r in self.ds_ket_qua:
                kq, d = r["kq"], r["diem"] or {}
                if che_do == "canh_bao" and not kq["canh_bao"]:
                    continue
                id_dong = self.bang.insert("", "end", values=(
                    r["file"], kq["sbd"] or "?", kq["ma_de"] or "?", d.get("tong_diem", ""),
                    d.get("dung_p1", ""), d.get("dung_p2", ""), d.get("dung_p3", ""),
                    "; ".join(kq["canh_bao"])), tags=("canh_bao",) if kq["canh_bao"] else ())
                self.ket_qua[id_dong] = r
        if che_do in ("tat_ca", "loi"):
            for ten, ly_do in self.ds_loi:
                self.bang.insert("", "end", values=(ten, "", "", "", "", "", "", f"LỖI: {ly_do}"), tags=("loi",))
        dau_tien = self.bang.get_children()
        if dau_tien:
            self.bang.selection_set(dau_tien[0])
            self.bang.focus(dau_tien[0])
            self._xem_truoc(None)
        else:
            self.anh_dang_xem = None
            self.anh_goc_xem = None
            self.duong_dan_anh_xem = None
            self._ve_chu_khung_anh("Không có phiếu nào trong bộ lọc này")
            self.bang_chi_tiet.delete(*self.bang_chi_tiet.get_children())
            self.nhan_chi_tiet.configure(text="Không có phiếu nào trong bộ lọc này")

    def _cap_nhat_thong_ke(self, ket_qua, loi):
        tong = len(ket_qua) + len(loi)
        so_cb = sum(1 for r in ket_qua if r["kq"]["canh_bao"])
        cac_diem = [r["diem"]["tong_diem"] for r in ket_qua if r["diem"] is not None]
        dong = f"Tổng: {tong} phiếu  |  Thành công: {len(ket_qua)}  |  Lỗi: {len(loi)}  |  Cảnh báo: {so_cb}"
        if cac_diem:
            tb = sum(cac_diem) / len(cac_diem)
            dong += f"  |  Đã chấm: {len(cac_diem)}  |  Điểm TB: {tb:.2f} (Cao nhất: {max(cac_diem):.2f}, Thấp nhất: {min(cac_diem):.2f})"
        self.nhan_thong_ke.configure(text=dong)

    def _cap_nhat_chi_tiet(self):
        self.bang_chi_tiet.delete(*self.bang_chi_tiet.get_children())
        chon = self.bang.focus() or (self.bang.selection() or [""])[0]
        if chon not in self.ket_qua:
            self.nhan_chi_tiet.configure(text="Phiếu lỗi: không có chi tiết bài làm")
            return
        r = self.ket_qua[chon]
        kq, d = r["kq"], r["diem"]
        tom_tat = f"SBD {kq['sbd'] or '?'} | Mã đề {kq['ma_de'] or '?'}"
        if d:
            tom_tat += f" | Tổng: {d['tong_diem']}đ (P.I: {d['dung_p1']}, P.II: {d['dung_p2']}, P.III: {d['dung_p3']})"
        elif self.dap_an_hien_tai:
            tom_tat += " | Không có đáp án cho mã đề này"
        else:
            tom_tat += " | Chưa chọn file đáp án"
        self.nhan_chi_tiet.configure(text=tom_tat)
        chi_sai = self.chi_xem_sai.get()
        for cau, hs, da, ket_qua, diem_str, tag in grader.chi_tiet(kq, self.dap_an_hien_tai):
            if chi_sai and tag == "dung":
                continue
            self.bang_chi_tiet.insert("", "end", values=(cau, hs, da, ket_qua, diem_str), tags=(tag,))

    def _ve_chu_khung_anh(self, chu):
        self.khung_anh.delete("all")
        w = max(200, self.khung_anh.winfo_width())
        h = max(200, self.khung_anh.winfo_height())
        self.khung_anh.create_text(w // 2, h // 2, text=chu, fill="#555555")
        self.khung_anh.configure(scrollregion=(0, 0, w, h))

    def _ti_le_hien_tai(self):
        if self.anh_goc_xem is None:
            return 1.0
        if self.ti_le_zoom is not None:
            return self.ti_le_zoom
        h, w = self.anh_goc_xem.shape[:2]
        cw = max(120, self.khung_anh.winfo_width() - 8)
        ch = max(120, self.khung_anh.winfo_height() - 8)
        return min(cw / w, ch / h)

    def _ve_lai_anh(self):
        self._hen_ve_anh = None
        if self.anh_goc_xem is None:
            return
        ti_le = max(0.15, min(2.5, self._ti_le_hien_tai()))
        self.anh_dang_xem = anh_tk_tu_mang(self.anh_goc_xem, ti_le)
        if self.anh_dang_xem is None:
            self._ve_chu_khung_anh("Không đọc được ảnh kiểm tra")
            return
        self.khung_anh.delete("all")
        iw, ih = self.anh_dang_xem.width(), self.anh_dang_xem.height()
        cw = max(iw, self.khung_anh.winfo_width())
        ch = max(ih, self.khung_anh.winfo_height())
        self.khung_anh.create_image(cw // 2, ch // 2, image=self.anh_dang_xem, anchor="center")
        self.khung_anh.configure(scrollregion=(0, 0, cw, ch))
        phan_tram = int(round(ti_le * 100))
        self.nhan_zoom.configure(text=f"Vừa khung ({phan_tram}%)" if self.ti_le_zoom is None else f"{phan_tram}%")

    def _khi_doi_co_anh(self, _event):
        if self.anh_goc_xem is None or self.ti_le_zoom is not None:
            return
        if self._hen_ve_anh is not None:
            self.after_cancel(self._hen_ve_anh)
        self._hen_ve_anh = self.after(60, self._ve_lai_anh)

    def _dat_zoom(self, gia_tri):
        self.ti_le_zoom = gia_tri
        self._ve_lai_anh()

    def _buoc_zoom(self, delta):
        if self.anh_goc_xem is None:
            return
        hien_tai = self._ti_le_hien_tai()
        self.ti_le_zoom = max(0.25, min(2.5, round(hien_tai + delta, 2)))
        self._ve_lai_anh()

    def _khi_cuon_anh(self, event):
        if self.anh_goc_xem is None:
            return
        if event.state & 0x4:  # Giữ Ctrl + lăn chuột để phóng to/thu nhỏ
            self._buoc_zoom(0.15 if event.delta > 0 else -0.15)
        else:
            self.khung_anh.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _xem_truoc(self, _event):
        self._cap_nhat_chi_tiet()
        chon = self.bang.focus() or (self.bang.selection() or [""])[0]
        if chon not in self.ket_qua:
            self.anh_dang_xem = None
            self.anh_goc_xem = None
            self.duong_dan_anh_xem = None
            self._ve_chu_khung_anh("Phiếu lỗi: không có ảnh kiểm tra")
            return
        duong_dan = self.ket_qua[chon]["anh_kiem_tra"]
        if duong_dan != self.duong_dan_anh_xem:
            self.duong_dan_anh_xem = duong_dan
            self.anh_goc_xem = doc_anh(duong_dan)
        if self.anh_goc_xem is None:
            self._ve_chu_khung_anh("Không đọc được ảnh kiểm tra")
        else:
            self._ve_lai_anh()

    def _mo_anh_kiem_tra(self, _event):
        chon = self.bang.focus() or (self.bang.selection() or [""])[0]
        if chon in self.ket_qua:
            mo_file(self.ket_qua[chon]["anh_kiem_tra"])


if __name__ == "__main__":
    UngDung().mainloop()
