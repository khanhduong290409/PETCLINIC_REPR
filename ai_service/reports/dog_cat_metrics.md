# Thi nghiem: Chi cho + meo, khong loc nguong so dong

> Script: `ai_service/scripts/train_dog_cat.py`

## 1. Du lieu

- Tong dong: **147** (cho: 75, meo: 72)
- So nhan benh: **48** (trong do 22 nhan chi co 1 dong)
- Dong it nhat: **1** (Ringworm)
- Dong nhieu nhat: **12** (Canine Parvovirus)

| Benh | Loai | So dong |
|---|---|---|
| Canine Parvovirus | Cho | 12 |
| Canine Distemper | Cho | 10 |
| Parvovirus | Cho | 9 |
| Gastroenteritis | Cho | 9 |
| Kennel Cough | Cho | 9 |
| Feline Infectious Peritonitis | Meo | 8 |
| Feline Calicivirus | Meo | 8 |
| Feline Herpesvirus | Meo | 7 |
| Feline Leukemia Virus | Meo | 6 |
| Canine Leptospirosis | Cho | 5 |
| Upper Respiratory Infection | Meo | 4 |
| Feline Upper Respiratory Infection | Meo | 4 |
| Pancreatitis | Cho | 4 |
| Panleukopenia | Meo | 3 |
| Feline Panleukopenia | Meo | 3 |
| Canine Hepatitis | Cho | 3 |
| Feline Asthma | Meo | 3 |
| Fungal Infection | Meo | 2 |
| Lyme Disease | Cho | 2 |
| Intestinal Parasites | Meo | 2 |
| Feline Leukemia | Meo | 2 |
| Feline Viral Rhinotracheitis | Meo | 2 |
| Feline Respiratory Disease Complex | Meo | 2 |
| Feline Rhinotracheitis | Meo | 2 |
| Leptospirosis | Cho | 2 |
| Distemper | Cho | 2 |
| Ringworm | Meo | 1 |
| Tick-Borne Disease | Cho | 1 |
| Arthritis | Cho | 1 |
| Heartworm Disease | Cho | 1 |
| Conjunctivitis | Meo | 1 |
| Chronic Bronchitis | Cho | 1 |
| Bordetella Infection | Cho | 1 |
| Inflammatory Bowel Disease | Meo | 1 |
| Allergic Rhinitis | Cho | 1 |
| Feline Renal Disease | Meo | 1 |
| Canine Flu | Cho | 1 |
| Hyperthyroidism | Meo | 1 |
| Feline Respiratory Infection | Meo | 1 |
| Feline Chlamydia | Meo | 1 |
| Canine Influenza | Cho | 1 |
| Feline Coronavirus | Meo | 1 |
| Canine Heartworm Disease | Cho | 1 |
| Feline Chlamydiosis | Meo | 1 |
| Canine Cough | Cho | 1 |
| Feline Immunodeficiency Virus | Meo | 1 |
| Canine Infectious Hepatitis | Cho | 1 |
| Feline Panleukopenia Virus | Meo | 1 |

## 2. Phuong phap

- Loc: chi giu **Dog** va **Cat**, **KHONG** bo benh theo nguong so dong.
- Pipeline: giong QD-18 (XGBoost, tham so notebook, tang cuong hoan vi trieu chung).
- Danh gia: split 80/20 x 5 seed, **khong stratify** (vi co 22+ nhan chi 1 dong).
- Dong test co nhan chua xuat hien trong train bi loai truoc khi do (ghi so luong).


## 3. Ket qua

| Cau hinh | Accuracy | ± std | F1 macro |
|---|---|---|---|
| Dog+Cat, hoan vi trieu chung | 0.226 | 0.082 | 0.177 |
| Dog+Cat, hoan vi + nhieu | 0.204 | 0.103 | 0.163 |

### Chi tiet theo seed

**Dog+Cat, hoan vi trieu chung**

| Seed | Accuracy | F1 macro | Dong test giu | Dong bo |
|---|---|---|---|---|
| 0 | 0.250 | 0.182 | 28 | 2 |
| 1 | 0.100 | 0.079 | 20 | 10 |
| 2 | 0.250 | 0.196 | 20 | 10 |
| 3 | 0.346 | 0.298 | 26 | 4 |
| 4 | 0.182 | 0.129 | 22 | 8 |

**Dog+Cat, hoan vi + nhieu**

| Seed | Accuracy | F1 macro | Dong test giu | Dong bo |
|---|---|---|---|---|
| 0 | 0.250 | 0.212 | 28 | 2 |
| 1 | 0.100 | 0.076 | 20 | 10 |
| 2 | 0.150 | 0.108 | 20 | 10 |
| 3 | 0.385 | 0.326 | 26 | 4 |
| 4 | 0.136 | 0.094 | 22 | 8 |


## 4. Nhan xet

- **48 nhan** voi 147 dong: trung binh 3 dong/nhan — qua it.
- **22 nhan chi 1 dong**: nhan nay hay roi vao train (mat het khi test), hoac roi vao test (bi loai vi model khong biet nhan nay).
- F1 macro rat thap do cac nhan it du lieu bi doan sai lien tuc.
- Accuracy cao gia tao: chi tinh tren dong test co nhan da xuat hien trong train.
- **So sanh voi QD-18 (chi cho, 4 nhan, acc 0.620 ± 0.075):** them meo va qua nhieu nhan lam model kem hon ro ret.
