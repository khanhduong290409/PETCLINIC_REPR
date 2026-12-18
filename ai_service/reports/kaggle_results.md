# Đánh giá kết quả — XGBoost, 12 bệnh + "Other" (QĐ-17)

> ⚠️ **Từ 2026-11-03 model này không còn chạy trên web** — đã thay bằng QĐ-18 (bỏ "Other", chỉ chó, tăng cường bằng
> hoán vị triệu chứng), số đo ở [`no_other_metrics.md`](no_other_metrics.md). File này giữ để so sánh.

> Viết tay, diễn giải số liệu trong [`kaggle_replica_metrics.md`](kaggle_replica_metrics.md) (file sinh tự động bởi
> `scripts/train_kaggle_replica.py`, chạy ngày 2026-10-22). Chạy lại script mà số liệu đổi thì phải sửa file này cho khớp.
> Model cũ 44 bệnh (QĐ-16) giữ làm thí nghiệm so sánh: [`ca_results.md`](ca_results.md), service `app_ca44.py`.

## 1. Bối cảnh

Theo yêu cầu của giảng viên, chức năng chẩn đoán làm theo notebook Kaggle "Animal Disease Prediction EDA + XGBoost"
trên cùng dataset `cleaned_animal_disease_prediction.csv` (431 dòng):

- Mọi bệnh chiếm **dưới 2%** dữ liệu (dưới 9 dòng) gộp thành nhãn **"Other"** → 12 bệnh + Other. "Other" chiếm **299/431 = 69.4%**.
- Xử lý dữ liệu đúng các bước của notebook (one-hot 4 ô triệu chứng theo vị trí, giữ 9 cột Yes/No, chọn 20 feature bằng SelectKBest).
- XGBoost với đúng tham số notebook đã chọn. Bản tái hiện đạt **0.7471** trên đúng lần chia của notebook (notebook in ra 0.7586); chạy bằng thư viện giống Kaggle thì ra **đúng 0.7586** (mục 6).

Khi đưa vào trang web, project thêm 4 bước mà notebook không có (QĐ-17):

| Bước thêm | Lý do |
|---|---|
| Lấy trung bình trên **mọi thứ tự** xếp triệu chứng vào `Symptom_1..4` | Notebook học theo vị trí ô (`Symptom_1_Coughing` khác `Symptom_3_Coughing`), nên cùng bộ triệu chứng mà bấm khác thứ tự sẽ ra kết quả khác |
| Cột Yes/No **suy ra từ triệu chứng đã chọn** | Người dùng không nhập riêng 9 ô Yes/No |
| **Species mask** (chỉ giữ lớp của loài + "Other") | Không để chó ra kết quả "cúm ngựa" |
| Cộng `Parvovirus` + `Canine Parvovirus` thành một | Notebook không gộp tên đồng nghĩa nên đây là 2 lớp của cùng một bệnh |

Giao diện chỉ hiện **6 loài** có bệnh cụ thể (chó, bò, ngựa, dê, cừu, lợn). Mèo (chỉ 1 dòng Gastroenteritis) và thỏ (không có bệnh nào) luôn ra "Other" nên bị ẩn.

## 2. Kết quả chính — đo đúng như app dự đoán

Split 80/20 stratified (như notebook), chạy 5 seed, chỉ chấm các dòng test của 6 loài hiển thị (61–71 dòng mỗi lượt), mục 4 của `kaggle_replica_metrics.md`:

| Seed | Luôn đoán "Other" | **Accuracy** | F1 macro | Accuracy trên ca có bệnh cụ thể (27 ca) |
|---|---|---|---|---|
| 42 (seed của notebook) | 0.557 | **0.656** | 0.312 | 0.296 |
| 0 | 0.609 | **0.493** | 0.198 | 0.148 |
| 1 | 0.614 | **0.514** | 0.196 | 0.111 |
| 2 | 0.614 | **0.557** | 0.188 | 0.185 |
| 3 | 0.620 | **0.563** | 0.259 | 0.259 |
| **Trung bình** | **0.603** | **0.557 ± 0.056** | **0.231 ± 0.048** | **0.200 ± 0.069** |

**Nhận xét:**
- Chỉ ở seed 42, đúng lần chia notebook dùng, model mới vượt mức "luôn đoán Other". Ở 4 seed còn lại model **thua** mức đoán bừa này 5–12 điểm. Phần 3 của `kaggle_replica_metrics.md` cho thấy điều tương tự với chính model notebook (8 loài, không có bước thêm nào): XGBoost 0.586–0.655 ở các seed khác, thấp hơn mức 0.690.
- Nghĩa là con số **0.7586 của notebook phần lớn nhờ lần chia seed 42**, không phải độ chính xác ổn định của model. Notebook chỉ chạy một lần chia và chỉ in accuracy.
- 4 bước thêm của project **không làm kết quả kém đi**. Đã kiểm tra thêm một lần ngoài script (không có trong báo cáo sinh tự động): trên cùng 6 loài, model notebook giữ nguyên (thứ tự gốc, Yes/No gốc, không mask) đạt trung bình ~0.548, còn cấu hình app đạt 0.557.

## 3. Theo bệnh (seed 42)

| Bệnh | Precision | Recall | Số ca test |
|---|---|---|---|
| `other` (Bệnh khác) | 0.67 | **0.94** | 34 |
| `parvo` | 0.67 | **1.00** | 4 |
| `gastroenteritis` | 1.00 | 0.50 | 2 |
| `pig_influenza` | 1.00 | 0.50 | 2 |
| `distemper` | 0.50 | 0.50 | 2 |
| `cow_brd` | 0.33 | 0.33 | 3 |
| `cow_tuberculosis`, `goat_cae`, `horse_eia`, `horse_influenza`, `kennel_cough`, `sheep_scrapie` | 0.00 | **0.00** | 2–3 mỗi bệnh |

- Model gần như luôn đoán "Other" (recall 0.94). **6/11 bệnh cụ thể không đoán đúng ca nào.**
- Mỗi bệnh chỉ có 2–4 ca test: sai một ca là recall lệch 25–50 điểm, nên bảng này chỉ để tham khảo xu hướng.
- Confusion matrix: [`kaggle_confusion_matrix.png`](kaggle_confusion_matrix.png).

## 4. So sánh với model cũ 44 bệnh (QĐ-16)

| | **Model cũ** — RF, 44 bệnh (QĐ-16) | **Model mới** — XGBoost, 12 bệnh + Other (QĐ-17) |
|---|---|---|
| Ai chọn | Người dùng | **Yêu cầu của giảng viên** |
| Dữ liệu train | 351 dòng (bỏ bệnh < 3 dòng, gộp tên đồng nghĩa) | 431 dòng (bệnh < 2% → "Other") |
| Nhãn | 44 bệnh cụ thể | 11 bệnh cụ thể (sau khi cộng parvo) + "Bệnh khác" |
| Loài trên giao diện | 8 | 6 (ẩn mèo, thỏ) |
| Cột Yes/No | Bỏ (mâu thuẫn với cột chữ) | Giữ như notebook |
| Cách đo | 3-fold stratified CV | Split 80/20, 5 seed |
| Mức đoán bừa | Bệnh phổ biến nhất của loài: **0.330** | Luôn đoán "Other": **0.603** |
| **Accuracy** | **0.425 ± 0.052** | **0.557 ± 0.056** |
| Hơn mức đoán bừa | **+0.10** | **−0.05** |
| F1 macro | 0.305 | 0.231 |
| Accuracy trên ca có bệnh cụ thể | 0.425 (mọi ca đều là bệnh cụ thể) | **0.200** |

*Số model cũ lấy nguyên từ [`ca_metrics.md`](ca_metrics.md), không chạy lại. Hai model khác số lớp và cách đo, nên F1 macro và accuracy không so trực tiếp được. Con số so được là **chênh lệch so với mức đoán bừa** và **accuracy trên ca có bệnh cụ thể**.*

**Nhận xét:** accuracy của model mới cao hơn (0.557 so với 0.425) nhưng chỉ vì 69% dữ liệu là "Other". So với mức đoán bừa của chính nó, model mới không học thêm được gì; model cũ hơn mức đoán bừa 10 điểm. Khi một con vật thật sự mắc một trong các bệnh cụ thể, model mới chỉ gọi đúng tên 1/5 ca, model cũ 2/5 ca (với nhiều bệnh hơn).

## 5. Giới hạn phải nêu trong báo cáo

1. **"Other" chiếm 69% dữ liệu.** Accuracy cao chủ yếu nhờ đoán "Other", mà kết quả "Bệnh khác" không giúp người dùng biết bệnh gì. Giao diện vì vậy hiện "Bệnh khác — chưa xác định được, nên đưa đi khám" kèm lời khuyên đi khám, không để trống.
2. **Một lần chia 80/20 không đáng tin:** đổi seed thì accuracy dao động 0.49–0.66. Test có 61–71 dòng, mỗi bệnh cụ thể chỉ 2–4 ca.
3. **Model học theo vị trí ô triệu chứng.** Dataset ghi triệu chứng vào 4 ô có thứ tự nhưng không mô tả ý nghĩa thứ tự. Project lấy trung bình trên mọi thứ tự để kết quả không phụ thuộc cách bấm.
4. **Người dùng chọn ít hơn 4 triệu chứng** thì ô thừa để trống. Trong dữ liệu gần như mọi dòng đủ 4 triệu chứng, nên model chưa gặp trường hợp này.
5. **Cột Yes/No:** giữ theo notebook dù đã đo được là mâu thuẫn với cột chữ (QĐ-16, `ca_metrics.md` mục 5). Thực tế khi fit trên 431 dòng, SelectKBest **không chọn cột Yes/No nào** vào 20 feature, nên chúng không ảnh hưởng đến model chạy trong app.
6. **Nhiều triệu chứng không có feature riêng:** trong 20 feature được chọn chỉ có ~7 loại triệu chứng (ho, què, li bì, nôn, tiêu chảy, khó thở, sưng chân), mỗi loại chỉ ở một vị trí ô. Các triệu chứng khác (sốt, chán ăn...) chỉ ảnh hưởng gián tiếp vì chiếm chỗ trong 4 ô.
7. Mèo và thỏ không có bệnh cụ thể nào sau khi gộp → bị ẩn khỏi giao diện.
8. **Không tinh chỉnh tham số** để nâng số: dùng đúng tham số notebook đã chọn.

## 6. Đối chiếu với số notebook in ra

Notebook chạy trên Kaggle ngày 2025-01-01 (Python 3.10.12). Ở môi trường của project (thư viện mới), XGBoost khớp gần đúng nhưng Random Forest lệch xa. Đã tìm ra nguyên nhân và dựng thêm một môi trường thư viện giống Kaggle (`requirements_kaggle_env.txt`, đặt ngoài repo ở `D:\kaggle_env`) để chạy lại.

**Nguyên nhân Random Forest lệch:** notebook dùng `class_weight="balanced"`. scikit-learn bản mới (1.9.1) **lấy mẫu bootstrap theo xác suất tỉ lệ với trọng số lớp**, nên mỗi cây chép lặp các bệnh hiếm rất nhiều lần và đoán bệnh hiếm quá tay. Bản cũ (1.2.2) lấy mẫu đều rồi mới nhân trọng số. Bằng chứng trên 30 `random_state` khác nhau (cùng dữ liệu, cùng tham số): RF thư viện mới 0.448–0.529; giả lập tay cách lấy mẫu cũ 0.678–0.759, có chứa 0.7356.

Split 80/20 seed 42, 87 dòng test, **đúng tham số notebook đã chọn** (mục 2b của hai báo cáo):

| Model | Notebook in ra | Thư viện mới (scikit-learn 1.9.1, xgboost 3.4.1) — [`kaggle_replica_metrics.md`](kaggle_replica_metrics.md) | Thư viện giống Kaggle (scikit-learn 1.2.2, xgboost 2.1.1) — [`kaggle_replica_metrics_kaggle_env.md`](kaggle_replica_metrics_kaggle_env.md) |
|---|---|---|---|
| Random Forest | 0.7356 | 0.4943 | **0.7356** ✅ |
| XGBoost | 0.7586 | 0.7471 | **0.7586** ✅ |

- Các bản xgboost đã thử (tham số notebook): 1.7.6 → 0.7126; 2.0.2 / 2.0.3 / 2.1.3 → 0.7356; **2.1.0 / 2.1.1 / 2.1.2 → 0.7586**. Chỉ dò phiên bản thư viện, không đổi tham số hay dữ liệu.
- **Còn một chỗ chưa khớp:** khi để RandomizedSearchCV tự tìm, Random Forest chọn đúng tham số notebook, nhưng XGBoost chọn bộ khác. 8 bộ tham số được thử trùng hệt notebook; ở máy này bộ của notebook xếp thứ 2 (CV F1 0.224 so với 0.247). Chưa xác định được nguyên nhân. Vì vậy mục 2 (tự tìm tham số) XGBoost ra 0.7241, còn mục 2b (đúng tham số notebook) ra đúng 0.7586.
- Cấu hình app (mục 4) chạy bằng thư viện giống Kaggle: trung bình 5 seed ~0.565, vẫn dưới mức "luôn đoán Other" 0.603 → **kết luận ở mục 2 không đổi**.
- `app.py` vẫn chạy bằng thư viện mới (`requirements_api.txt`). Môi trường giống Kaggle chỉ dùng để đối chiếu số.

## 7. Kết luận

- Model mới làm đúng yêu cầu của giảng viên: tái hiện notebook **đúng từng chữ số** khi dùng thư viện giống Kaggle (RF 0.7356, XGBoost 0.7586 — mục 6) và chạy được trong trang `/ai-diagnosis`.
- Đo trung thực trên nhiều lần chia, model **không vượt được** mức "luôn đoán Other" (0.557 so với 0.603). Con số 0.7586 của notebook là của một lần chia may mắn.
- Model chỉ phù hợp **sàng lọc thô**: gợi ý top-3 kèm khuyến nghị đi khám, đúng thiết kế QĐ-15 (khung lưu ý, cảnh báo, nút đặt lịch).
- Hướng cải thiện vẫn là **dữ liệu tốt hơn**, giống kết luận của model cũ (`ca_results.md` mục 7).
- Bài học về tái hiện: cùng code, cùng `random_state`, nhưng khác phiên bản thư viện thì RF lệch tới 24 điểm accuracy. Báo cáo sinh tự động giờ ghi phiên bản thư viện ở đầu file.
