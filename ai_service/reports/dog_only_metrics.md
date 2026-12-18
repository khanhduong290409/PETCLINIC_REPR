# Train model riêng cho chó — dog_only (QĐ-18 biến thể)

> Sinh tự động bởi `ai_service/scripts/train_dog_only.py`.

Khác QĐ-18: chỉ dùng 48 dòng `Animal_Type == Dog` để train và split, SelectKBest được fit trên 48 dòng → chọn feature bệnh chó thay vì feature loài.

Tham số XGBoost: giống notebook (không thay đổi).

Baseline QĐ-18 (train 132 dòng, chỉ đo trên chó): **0.620 ± 0.075**, F1 macro **0.583**

| Seed | Accuracy | F1 macro | Nhãn thật | Nhãn đoán | Lỗi |
|---|---|---|---|---|---|
| 42 | 0.300 | 0.216 | gastroenteritis / parvo / parvo / distemper / parvo / kennel_cough / kennel_cough / gastroenteritis / parvo / distemper | gastroenteritis / parvo / parvo / parvo / gastroenteritis / parvo / parvo / parvo / kennel_cough / parvo | — |
| 0 | 0.600 | 0.473 | distemper / parvo / gastroenteritis / distemper / parvo / parvo / kennel_cough / parvo / kennel_cough / gastroenteritis | parvo / parvo / parvo / distemper / parvo / parvo / kennel_cough / parvo / parvo / distemper | — |
| 1 | 0.300 | 0.136 | parvo / gastroenteritis / distemper / parvo / gastroenteritis / parvo / kennel_cough / distemper / kennel_cough / parvo | parvo / distemper / parvo / gastroenteritis / parvo / parvo / parvo / gastroenteritis / parvo / parvo | — |
| 2 | 0.200 | 0.217 | parvo / distemper / parvo / distemper / parvo / gastroenteritis / gastroenteritis / parvo / kennel_cough / kennel_cough | gastroenteritis / parvo / gastroenteritis / distemper / kennel_cough / parvo / parvo / parvo / parvo / parvo | — |
| 3 | 0.500 | 0.321 | parvo / gastroenteritis / parvo / distemper / kennel_cough / kennel_cough / gastroenteritis / parvo / parvo / distemper | parvo / parvo / parvo / distemper / parvo / parvo / parvo / parvo / parvo / parvo | — |
| **TB** | **0.380 ± 0.147** | **0.273** | | | |

**So với baseline QĐ-18:** Δ accuracy = **-0.240**, Δ F1 = **-0.310**

❌ Không cải thiện so với baseline


## Top 10 feature quan trọng nhất (seed 42)

| Feature | Importance |
|---|---|
| Nasal_Discharge | 0.1052 |
| Age | 0.0940 |
| Labored_Breathing | 0.0891 |
| Coughing | 0.0836 |
| Duration_Num | 0.0821 |
| Weight_Category | 0.0819 |
| Vomiting | 0.0818 |
| Breed | 0.0787 |
| Body_Temperature | 0.0678 |
| Heart_Rate | 0.0596 |

## Nhận xét

- Train riêng chó: SelectKBest fit trên 48 dòng chó → chọn feature phân biệt bệnh chó
- Rủi ro: 48 dòng rất ít, kết quả variance cao
- Nếu top feature bao gồm Vomiting/Diarrhea/Fever/Lethargy → pipeline đúng hướng
