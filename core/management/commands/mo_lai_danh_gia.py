"""Mở lại đánh giá của một buổi đã hoàn tất (phục vụ DEMO):  python manage.py mo_lai_danh_gia BH-00144

Đưa buổi về "Đã lên lịch" để gia sư nhập lại phiếu đánh giá và bấm xác nhận từ đầu: xóa nội dung đánh giá, trừ 1 buổi khỏi khóa,
bỏ thù lao + hậu kiểm của buổi, đặt lại cờ đã gửi Zalo/email, gia hạn thời gian xác nhận thêm 12 giờ. KHÔNG đụng tới phòng Zoom
và bản ghi. Chỉ dùng cho buổi chưa nằm trong đối soát đã chốt.
"""

from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from core.models import BuoiHoc, HauKiemBuoi, KhoaHoc, ThuLao
from core.services.nhat_ky import ghi_nhat_ky


class Command(BaseCommand):
    help = "Mở lại đánh giá của buổi đã hoàn tất để gia sư đánh giá lại (demo)."

    def add_arguments(self, parser):
        parser.add_argument("ma_buoi", help="VD: BH-00144")

    def handle(self, *args, ma_buoi, **opts):
        so = ma_buoi.upper().replace("BH-", "").lstrip("0")
        b = BuoiHoc.objects.filter(pk=int(so)).first() if so.isdigit() else None
        if not b:
            raise CommandError(f"Không tìm thấy buổi {ma_buoi}.")
        if b.trang_thai != BuoiHoc.TrangThai.HOAN_TAT:
            raise CommandError(f"{b.ma} đang ở trạng thái \"{b.get_trang_thai_display()}\", chỉ mở lại được buổi Hoàn tất.")
        tl = ThuLao.objects.filter(buoi_hoc=b).first()
        if tl and tl.trang_thai not in (ThuLao.TrangThai.TAM_TINH, ThuLao.TrangThai.TAM_GIU):
            raise CommandError(f"Thù lao của {b.ma} đã đối soát ({tl.get_trang_thai_display()}), không mở lại được.")
        with transaction.atomic():
            if b.khoa_hoc_id:
                KhoaHoc.objects.filter(pk=b.khoa_hoc_id, so_buoi_da_dung__gt=0).update(so_buoi_da_dung=F("so_buoi_da_dung") - 1)
                KhoaHoc.objects.filter(pk=b.khoa_hoc_id, trang_thai=KhoaHoc.TrangThai.HOAN_THANH).update(
                    trang_thai=KhoaHoc.TrangThai.DANG_HOC, hoan_thanh_luc=None)
            ThuLao.objects.filter(buoi_hoc=b).delete()
            HauKiemBuoi.objects.filter(buoi_hoc=b).delete()
            BuoiHoc.objects.filter(pk=b.pk).update(
                trang_thai=BuoiHoc.TrangThai.DA_LEN_LICH, xac_nhan_luc=None, noi_dung="", xep_loai="", danh_gia="",
                dan_do_buoi_sau="", ghi_chu_tuyen_sinh="", so_thu_tu=None, kiem_tra=BuoiHoc.KiemTra.CHUA_KIEM_TRA,
                kiem_tra_ghi_chu="", zalo_trang_thai=BuoiHoc.GuiZalo.CHUA_GUI, email_trang_thai=BuoiHoc.GuiZalo.CHUA_GUI,
                da_nhac_han=False, han_xac_nhan=timezone.now() + timedelta(hours=12), cap_nhat_luc=timezone.now())
            ghi_nhat_ky(None, "Mở lại đánh giá buổi học (demo)", b.ma, "Đưa về Đã lên lịch để gia sư đánh giá lại")
        self.stdout.write(self.style.SUCCESS(
            f"Đã mở lại {b.ma}: gia sư {b.gia_su.ho_ten} vào Buổi học → {b.ma} để đánh giá và xác nhận lại (hạn 12 giờ)."))
