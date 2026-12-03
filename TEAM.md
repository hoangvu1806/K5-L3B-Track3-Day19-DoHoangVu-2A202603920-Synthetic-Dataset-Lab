# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): `DoHoangVu` *(làm cá nhân)*
- Lớp: `L3B`
- Nơi nộp: Repo `K5-L3B-Track3-Day19-DoHoangVu-2A202603920-Synthetic-Dataset-Lab`
- Task chọn: Chia tiền nhậu kiểu "hội bạn oái oăm" (`env.py`)

## Thành viên

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Đỗ Hoàng Vũ | 2A202603920 | Environment, Verifier, Red-team, Dataset & README (Cá nhân) |

## Cá nhân

## DoHoangVu-2A202603920

### Phần việc phụ trách

- **Phần 1 (Environment & Verifier):** `env.py`, `test_redteam.py`.
- **Phần 2 (Sinh, chấm, lọc dataset & Báo cáo):** `generate_dataset.py`, `data_4b/` (dataset chính), `data/` (dataset đối chứng), `README.md`.

### Đóng góp cụ thể

- **Task & Environment:** Tạo bài toán chia tiền nhậu cho 3–6 thành viên chọn ngẫu nhiên từ nhóm (`Vũ`, `Đô mixue`, `Giang`, `Jack`, `Soopi`, `Huấn`), sinh ngược ràng buộc từ `reference_solution` nên 100% màn chơi đều có nghiệm, hỗ trợ cả giao diện từng bước (`BillSplitEnv.reset/step`) và single-turn JSON (`verify`).
- **Verifier & Red-team:** Verifier kiểm tra 4 tầng (parse `ANSWER: {...}` cuối cùng, khớp đúng tập thành viên, số nguyên $\ge 0$ chặn `bool`/`float`, khớp tổng bill, và kiểm từng ràng buộc). Đã thử 7 ca lách luật (tiền âm, số lẻ `.5`, `bool`, người ma, thiếu người, output rỗng/thiếu `ANSWER:`, in 2 khối JSON).
- **Dataset chính (`data_4b/`):** Chạy `google/gemma-3-4b-it` (`temperature=0.8`, `difficulty=hard`, `seed 0..39`, `k=4`) tổng `160` lượt (`0` lỗi API), thu được `108` lượt `PASS` (`67.50%`), giữ `82` mẫu `PASS` sau dedupe (`data_4b/dataset_pass.jsonl`), `52` lượt `FAIL` (`data_4b/dataset_fail_samples.jsonl`), phân bổ `18` task toàn PASS · `16` task mixed · `6` task toàn FAIL.
- **Dataset đối chứng (`data/`):** Chạy cùng cấu hình với `google/gemma-3-12b-it`, đạt `142/160` `PASS` (`88.75%`), `106` mẫu sau dedupe, `18` `FAIL` (`24` toàn PASS · `16` mixed · `0` toàn FAIL).
- **AI coding assistant:** Có sử dụng AI coding assistant để hỗ trợ viết code, chạy thử nghiệm và tổng hợp báo cáo; đã kiểm tra lại toàn bộ test và số liệu thực tế.

### Bằng chứng

- File code & dữ liệu chính: `env.py`, `test_redteam.py`, `generate_dataset.py`, `data_4b/stats.json`, `data_4b/dataset_pass.jsonl`, `data_4b/dataset_fail_samples.jsonl`, `README.md`.
- File đối chứng 12B: `data/stats.json`, `data/dataset_pass.jsonl`, `data/dataset_fail_samples.jsonl`.
- Lệnh kiểm tra lại:
  - `python -m unittest test_redteam.py -v` (10/10 tests PASS)
  - `python -u generate_dataset.py --start-seed 0 --num-tasks 40 --k 4 --difficulty hard --out-dir data_4b --model "google/gemma-3-4b-it" --workers 12`
