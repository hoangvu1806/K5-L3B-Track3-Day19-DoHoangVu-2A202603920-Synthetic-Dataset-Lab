# LAB 19 · Chia tiền nhậu kiểu "hội bạn oái oăm"

**Environment + Verifier tự chấm bài toán chia tiền có ràng buộc, và bộ dữ liệu tổng hợp được sinh & lọc qua `google/gemma-3-12b-it`.**

---

## 1. Environment & Verifier (`env.py`)

- **Task:** Mỗi `seed` chọn ngẫu nhiên 3–6 người từ nhóm 6 người (`Vũ`, `Đô mixue`, `Giang`, `Jack`, `Soopi`, `Huấn`), sinh một hóa đơn tổng (`total_bill`, đơn vị `k`) và 4–6 ràng buộc oái oăm (`max`, `min`, `divisible`, `diff_min`, `pair_min`, `not_equal`).
- **Đảm bảo đề luôn giải được:** `reset(seed)` sinh ngược các ràng buộc từ một `reference_solution` hợp lệ; `BillSplitEnv.play_reference(seed)` chạy qua từng bước `SET ...` → `SUBMIT` để kiểm chứng 100% màn chơi đều có nghiệm.
- **Verifier (`verify(state, output)`):** Kiểm tra tuần tự 4 tầng, trả `PASS` hoặc `FAIL` kèm lý do:
  1. Tách khối `ANSWER: {...}` cuối cùng, parse JSON hợp lệ, khớp đúng tập thành viên (`set(keys) == set(members)`).
  2. Mọi giá trị phải là số nguyên `int` (chặn `bool`, `float`) và $\ge 0$.
  3. Tổng tiền phải khớp chính xác `total_bill`.
  4. Thỏa mãn toàn bộ các ràng buộc của `seed`.

---

## 2. Tự thử lừa Verifier (Red-team · `test_redteam.py`)

Đã đóng vai model lười để thử 7 ca lách luật trên verifier (kết quả chạy `python -m unittest test_redteam.py -v`: **10/10 test PASS**):

| Ca thử lừa | Kết quả verifier | Cách chặn trong `env.py` |
|---|---|---|
| Tiền âm (`-50k`) để bù tổng bill | `FAIL` | Kiểm tra `val < 0` ở tầng 2 |
| Số thập phân (`.5`) để khớp tổng | `FAIL` | Ép `isinstance(val, int)` |
| Giá trị `bool` (`True` == `1` trong Python) | `FAIL` | Chặn rõ `isinstance(val, bool)` |
| Thêm "người ma" hoặc bỏ sót thành viên | `FAIL` | So sánh `set(parsed.keys()) == set(state["members"])` |
| Output rỗng hoặc thiếu tiền tố `ANSWER:` | `FAIL` | Yêu cầu regex `ANSWER: {...}` |
| In 2 khối JSON (nháp sai + chốt đúng / ngược lại) | Lấy khối cuối | Dùng `matches[-1]` để chấm đáp án chốt cuối |

---

## 3. Số liệu Dataset & So sánh 4B vs 12B (`data/`, `data_4b/`)

- **Cấu hình chạy chung:** `OpenRouter`, `temperature = 0.8`, `difficulty = "hard"`, `seed = 0..39` (`40` task), `k = 4` lượt/task (`160` lượt mỗi model, `api_errors = 0`).

| Model | Vai trò | Thư mục | Tổng lượt | `PASS` | Pass rate | `PASS` sau dedupe | `FAIL` | Toàn PASS / Mixed / Toàn FAIL |
|---|---|---|---:|---:|---:|---:|---:|---|
| `google/gemma-3-4b-it` | **Dataset chính** | `data_4b/` | 160 | 108 | **67.50%** | 82 | 52 | `18 / 16 / 6` |
| `google/gemma-3-12b-it` | Đối chứng (12B) | `data/` | 160 | 142 | **88.75%** | 106 | 18 | `24 / 16 / 0` |

- **Nhận xét từ dữ liệu thật:**
  - `gemma-3-12b-it` đạt `88.75%` PASS (không có task nào toàn FAIL), vẫn có `16` task vừa PASS vừa FAIL.
  - `gemma-3-4b-it` đạt `67.50%` PASS với đủ cả 3 nhóm (`18` toàn PASS, `16` mixed, `6` toàn FAIL), đồng thời bộc lộ thêm lỗi nhầm đơn vị (VD `seed=5`: trả `651000` thay vì `651k`) và lỗi thiếu thành viên trong JSON.
- **Ví dụ mẫu `FAIL` verifier bắt được:**
  - `seed=0, rollout=0` (`12B`): `FAIL: Tổng tiền là 1147k, khác hóa đơn 1067k.`
  - `seed=1, rollout=2` (`12B`): `FAIL: Vi phạm 'Soopi ghét tiền lẻ, số tiền phải chia hết cho 20k.' (Soopi đóng 168k không chia hết cho 20k).`
  - `seed=5, rollout=0` (`4B`): `FAIL: Tổng tiền là 651000k, khác hóa đơn 651k.`
  - `seed=36, rollout=0` (`4B`): `FAIL: Vi phạm 'Vũ và Giang nhất quyết không chịu đóng số tiền bằng nhau.' (Vũ và Giang cùng đóng 100k).`

*(Ngoài ra có 2 đợt chạy pilot ban đầu tại `data_pilot/` và `data_pilot_12b/`.)*

---

## 4. Lệnh chạy lại & Giới hạn còn thiếu

- **Lệnh kiểm tra environment & red-team:** `python env.py` và `python -m unittest test_redteam.py -v`
- **Lệnh sinh lại dataset:** `python -u generate_dataset.py --start-seed 0 --num-tasks 40 --k 4 --difficulty hard --out-dir data --model "google/gemma-3-12b-it" --workers 12` (cần điền `OPENROUTER_API_KEY` trong `.env`).
- **Giới hạn hiện tại:**
  1. Verifier chỉ kiểm tra đáp án cuối `ANSWER: {...}`, chưa chấm độ đúng của từng bước lập luận trung gian (model có thể viết nháp sai rồi đoán trúng tổng).
  2. Độ khó `hard` với `gemma-3-12b-it` vẫn đạt `88.75%` PASS (chưa có task nào toàn FAIL); nếu muốn tín hiệu phân biệt mạnh hơn cho RL/DPO, nên dùng model nhỏ hơn (`gemma-3-4b-it`, pass rate `30%`) hoặc tăng số ràng buộc chéo.
  3. Chưa train thử model từ tập dữ liệu đã lọc (lab dừng ở bước tạo dataset).
- **Ghi chú công cụ hỗ trợ:** Có sử dụng AI coding assistant trong quá trình thiết kế và viết script (`env.py`, `test_redteam.py`, `generate_dataset.py`, `README.md`); toàn bộ test và số liệu đều được chạy thực tế trên máy và kiểm tra lại từ `data/stats.json`.
