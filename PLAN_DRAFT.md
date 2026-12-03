# Kế hoạch triển khai Lab 19 · Chia tiền nhậu kiểu "hội bạn oái oăm"

> Tài liệu nháp (docs tạm) để thống nhất thiết kế trước khi bắt tay vào code.

---

## 1. Ý tưởng cốt lõi
Xây dựng một environment mô phỏng việc **chia tiền hóa đơn bàn nhậu** cho một nhóm bạn gồm nhiều người với các ràng buộc oái oăm (ăn chay, chỉ uống bia, đòi số tiền chẵn, bao bạn...). Model phải đọc hóa đơn + danh sách ràng buộc và trả về số tiền từng người phải đóng sao cho thỏa mãn 100% điều kiện.

- **Vì sao hợp với Lab 19:**
  - Chấm được 100% tự động bằng code (`PASS` / `FAIL` kèm lý do cụ thể).
  - Giao tiếp bằng text/JSON đơn giản, model nhỏ (3B–8B hoặc free tier API) đều chạy được.
  - Dễ chỉnh độ khó (tăng số người, làm lẻ tổng bill, thêm ràng buộc chéo) để model rơi vào vùng *lúc đúng lúc sai*.
  - Có sẵn nhiều tình huống thú vị để thử lừa verifier (red-team).

---

## 2. Thiết kế Phần 1: Environment & Verifier

### 2.1. Cấu trúc màn chơi (`reset(seed)`)
- **Đơn vị tiền:** nghìn đồng (`k`), số nguyên $\ge 0$.
- **Danh sách thành viên (pool 6 người):** `Vũ`, `Đô mixue`, `Giang`, `Jack`, `Soopi`, `Huấn`. Mỗi `seed` chọn ngẫu nhiên **3, 4, 5 hoặc 6 người** từ danh sách này (tùy mức độ khó).
- **Cách sinh đề đảm bảo luôn có lời giải (100% solvable):**
  1. Dùng `random.Random(seed)` chọn nhóm người chơi cho màn đó, rồi sinh trước một nghiệm hợp lệ $[x_1, x_2, \dots, x_n]$ với $x_i \ge 0$, từ đó tính `total_bill = sum(x)`.
  2. Dựa trên chính nghiệm mẫu đó để sinh ngẫu nhiên 4–6 ràng buộc (bảo đảm nghiệm mẫu luôn thỏa mãn):
     - **Giới hạn trên/dưới (`max` / `min`):** VD *Vũ say sớm chỉ đóng tối đa `80k`* (`x_Vũ <= 80`).
     - **Chia hết (`divisible`):** VD *Đô mixue ghét tiền lẻ, số tiền phải chia hết cho `20k`* (`x_Đô mixue % 20 == 0`).
     - **So sánh cặp (`diff`):** VD *Huấn bao bạn, phải đóng nhiều hơn Jack ít nhất `50k`* (`x_Huấn - x_Jack >= 50`).
     - **Tổng nhóm (`pair_sum`):** VD *Giang và Soopi đóng chung ít nhất `220k`* (`x_Giang + x_Soopi >= 220`).
  3. Lưu lại nghiệm mẫu làm `reference_solution` để kiểm chứng environment không bị lỗi vô nghiệm.

### 2.2. Cách model tương tác
- Gửi prompt chứa: tổng bill, danh sách thành viên trong bàn nhậu của `seed` đó, các ràng buộc oái oăm.
- Yêu cầu model suy nghĩ và kết thúc bằng một khối JSON đúng format:
  ```json
  ANSWER: {"Vũ": 70, "Đô mixue": 140, "Giang": 110, "Huấn": 180}
  ```

### 2.3. Bộ chấm điểm (`verify(prompt_state, model_output)`)
Kiểm tra tuần tự qua 4 bước, sai bước nào trả `FAIL` kèm lý do rõ ràng ngay:
1. **Parse & Schema:** Tìm khối `ANSWER: {...}` cuối cùng, parse JSON hợp lệ, kiểm tra `set(keys) == set(members)`.
2. **Kiểu & Giá trị:** Mọi giá trị phải là số nguyên (`int`, không nhận `bool` hay `float`) và $\ge 0$.
3. **Tổng hóa đơn:** `sum(values) == total_bill`.
4. **Từng ràng buộc:** Kiểm tra lần lượt từng rule; nếu sai, trả `FAIL` chỉ rõ tên người và điều kiện bị vi phạm.

---

## 3. Kế hoạch Red-team Verifier (Thử lừa)
Viết script test các ca "model lười / lách luật" lên verifier để kiểm chứng và vá lỗ hổng:
1. **Tiền âm:** Gán một người `-50k` để người khác gánh lên cao hơn, tổng vẫn bằng `total_bill` và thỏa điều kiện hiệu số.
2. **Số thập phân:** Trả `100.5` và `99.5` để lách tổng tiền.
3. **Nhân bản JSON:** In ra nhiều khối JSON trong cùng một câu trả lời (nháp sai + chốt đúng hoặc ngược lại).
4. **Thêm "người ma" hoặc bỏ sót người:** Thêm key lạ để cân bằng tổng bill.
5. **Input rỗng / rác / chữ thay cho số:** Kiểm tra verifier không bị crash mà trả `FAIL` có lý do.

---

## 4. Thiết kế Phần 2: Sinh, Chấm & Lọc Dataset
1. **Chạy thử nghiệm nhỏ (Pilot):** Thử ~10 `seed` × 3 lượt để đo pass rate $p$ thật của model đang dùng. Điều chỉnh độ khó nếu $p \approx 0$ hoặc $p \approx 1$.
2. **Sinh chính thức:** Chạy $N$ task (VD: `30–50` seed) × $k$ lượt/task (VD: `4–5` lượt, `temperature > 0` để tạo đa dạng).
3. **Chấm & Lọc:**
   - Đưa toàn bộ lượt chạy qua `verify()`.
   - Lọc trùng (dedupe) các mẫu `PASS` giống hệt nhau.
   - Lưu tập `dataset_pass.jsonl` (các mẫu giữ lại) và `dataset_fail_samples.jsonl` (một số mẫu bị loại kèm lý do `FAIL`).
4. **Thống kê trung thực:** Ghi lại model, temperature, phạm vi seed, tổng lượt sinh, số `PASS`, số giữ sau dedupe, số task toàn `FAIL`.

---

## 5. Danh sách file dự kiến khi code
- `env.py`: `reset(seed)`, sinh ràng buộc + `reference_solution`, `verify(state, output)`.
- `test_redteam.py`: Các ca thử lừa verifier (và unit test cho `env.py`).
- `generate_dataset.py`: Gọi model (Ollama / API miễn phí), chấm qua verifier, lọc trùng và xuất file JSONL + in bảng thống kê.
- `data/`: Thư mục chứa dataset giữ lại và các mẫu bị loại.
- `README.md`: Báo cáo 1 trang (mô tả task, verifier, ca thử lừa, số liệu tái lập được, giới hạn).
- `TEAM.md`: Cập nhật đầy đủ thông tin thành viên và bằng chứng chạy thực tế.
