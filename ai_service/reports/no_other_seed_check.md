# Kiểm tra số 0.620 của QĐ-18: 5 seed và dòng trùng

> ⚠️ **File này sinh tự động bởi `ai_service/scripts/check_no_other_seeds.py`. Đừng sửa tay.**

**Ngày chạy:** 2026-11-23 · Gọi đúng hàm của `train_no_other.py`, cấu hình hoán vị triệu chứng, kịch bản đủ chỉ số, chỉ tính trên chó.

| Nhóm seed | Accuracy (cách đo cũ) | Bỏ dòng test có bản sao trong train | Luôn đoán parvo trên cùng các dòng đó | Khung đo mới (`scenario_eval.py`) trên cùng cách chia |
|---|---|---|---|---|
| 5 seed của báo cáo (42, 0, 1, 2, 3) | 0.620 ± 0.075 | 0.568 | 0.409 | 0.620 |
| 55 seed còn lại trong 0..59 | 0.499 ± 0.126 | 0.433 | 0.420 | 0.506 |
| Cả 60 seed | 0.509 ± 0.127 | 0.444 | 0.419 | 0.516 |

- Dòng test có bản sao trong train: đúng 1.000 (n=68, gộp 60 seed).
- Bốc ngẫu nhiên 5 seed trong 60 (20000 lần): 2.3% số lần đạt ≥ 0.620.
- Model notebook (QĐ-17): 431 dòng có 10 dòng là bản sao của dòng khác; ở lần chia seed 42, 4/87 dòng test có bản sao trong tập train.
