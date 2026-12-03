"""Sinh, chấm và lọc dataset từ environment Chia tiền nhậu qua OpenRouter."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from env import extract_answer_json, reset, verify


def load_dotenv(path: str = ".env") -> None:
    """Đọc các biến từ file .env vào os.environ (không ghi đè biến đã có)."""
    env_path = Path(path)
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def call_openrouter(
    prompt: str,
    model: str,
    temperature: float,
    api_key: str,
    base_url: str,
    max_retries: int = 3,
    timeout: int = 30,
) -> str:
    """Gọi OpenRouter Chat Completions API bằng thư viện chuẩn Python."""
    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "temperature": temperature,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Bạn là trợ lý giải toán logic cẩn thận. "
                    "Hãy tính toán từng bước ngắn gọn, rồi kết thúc bằng đúng 1 dòng ANSWER: {...} hợp lệ."
                ),
            },
            {"role": "user", "content": prompt},
        ],
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/lab19-billsplit",
        "X-Title": "Lab19-BillSplit",
    }

    last_err: Exception | None = None
    for attempt in range(max_retries):
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            return body["choices"][0]["message"]["content"] or ""
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            last_err = RuntimeError(f"HTTP {exc.code}: {err_body[:300]}")
            if exc.code in (429, 500, 502, 503, 504) and attempt < max_retries - 1:
                time.sleep(2 ** (attempt + 1))
                continue
            raise last_err
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            if attempt < max_retries - 1:
                time.sleep(2 ** (attempt + 1))
                continue
            raise
    raise RuntimeError(f"Gọi API thất bại: {last_err}")


def run_generation(
    start_seed: int,
    num_tasks: int,
    k: int,
    difficulty: str,
    out_dir: Path,
    delay: float,
    model_override: str | None = None,
    workers: int = 5,
) -> dict[str, Any]:
    """Chạy sinh -> chấm -> lọc và lưu kết quả ra thư mục out_dir."""
    load_dotenv()
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key or api_key == "your_openrouter_api_key_here":
        raise SystemExit("Lỗi: Chưa điền OPENROUTER_API_KEY hợp lệ trong .env")

    base_url = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").strip()
    model = (model_override or os.environ.get("OPENROUTER_MODEL", "liquid/lfm-3-1.7b:free")).strip()
    temperature = float(os.environ.get("TEMPERATURE", "0.8"))

    out_dir.mkdir(parents=True, exist_ok=True)
    states = {seed: reset(seed=seed, difficulty=difficulty) for seed in range(start_seed, start_seed + num_tasks)}
    jobs = [(seed, rollout) for seed in range(start_seed, start_seed + num_tasks) for rollout in range(k)]

    def _run_one(job: tuple[int, int]) -> dict[str, Any]:
        seed, rollout = job
        state = states[seed]
        if delay > 0:
            time.sleep(delay)
        try:
            raw_output = call_openrouter(
                prompt=state["prompt"],
                model=model,
                temperature=temperature,
                api_key=api_key,
                base_url=base_url,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"[seed={seed} | lượt {rollout + 1}/{k}] API_ERROR: {exc}", flush=True)
            return {
                "seed": seed,
                "rollout": rollout,
                "difficulty": difficulty,
                "model": model,
                "temperature": temperature,
                "passed": False,
                "api_error": str(exc),
                "reason": "API_ERROR",
                "prompt": state["prompt"],
                "output": "",
            }

        passed, reason = verify(state, raw_output)
        status_tag = "PASS" if passed else "FAIL"
        print(f"[seed={seed} | lượt {rollout + 1}/{k}] {status_tag} - {reason}", flush=True)
        return {
            "seed": seed,
            "rollout": rollout,
            "difficulty": difficulty,
            "model": model,
            "temperature": temperature,
            "members": state["members"],
            "total_bill": state["total_bill"],
            "passed": passed,
            "reason": reason,
            "prompt": state["prompt"],
            "output": raw_output,
        }

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        all_runs = list(pool.map(_run_one, jobs))

    all_runs.sort(key=lambda r: (r["seed"], r["rollout"]))
    pass_deduped: list[dict[str, Any]] = []
    fail_samples: list[dict[str, Any]] = []
    seen_solutions: set[tuple[int, str]] = set()

    api_errors = sum(1 for r in all_runs if r.get("reason") == "API_ERROR")
    tasks_all_pass = 0
    tasks_mixed = 0
    tasks_all_fail = 0

    for seed in range(start_seed, start_seed + num_tasks):
        seed_runs = [r for r in all_runs if r["seed"] == seed and r.get("reason") != "API_ERROR"]
        if not seed_runs:
            continue
        p_cnt = sum(1 for r in seed_runs if r["passed"])
        if p_cnt == len(seed_runs):
            tasks_all_pass += 1
        elif p_cnt == 0:
            tasks_all_fail += 1
        else:
            tasks_mixed += 1

    for record in all_runs:
        if record.get("reason") == "API_ERROR":
            continue
        if record["passed"]:
            parsed, _ = extract_answer_json(record["output"])
            dedupe_key = (record["seed"], json.dumps(parsed, sort_keys=True, ensure_ascii=False))
            if dedupe_key not in seen_solutions:
                seen_solutions.add(dedupe_key)
                pass_deduped.append(record)
        else:
            fail_samples.append(record)

    valid_rollouts = len(all_runs) - api_errors
    pass_count = sum(1 for r in all_runs if r["passed"])
    stats = {
        "model": model,
        "temperature": temperature,
        "difficulty": difficulty,
        "start_seed": start_seed,
        "num_tasks": num_tasks,
        "rollouts_per_task": k,
        "total_attempted": len(all_runs),
        "api_errors": api_errors,
        "valid_rollouts": valid_rollouts,
        "pass_count": pass_count,
        "pass_rate": round(pass_count / valid_rollouts, 4) if valid_rollouts else 0.0,
        "pass_after_dedupe": len(pass_deduped),
        "fail_count": valid_rollouts - pass_count,
        "tasks_all_pass": tasks_all_pass,
        "tasks_mixed": tasks_mixed,
        "tasks_all_fail": tasks_all_fail,
    }

    def _write_jsonl(file_path: Path, rows: list[dict[str, Any]]) -> None:
        with file_path.open("w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    _write_jsonl(out_dir / "all_runs.jsonl", all_runs)
    _write_jsonl(out_dir / "dataset_pass.jsonl", pass_deduped)
    _write_jsonl(out_dir / "dataset_fail_samples.jsonl", fail_samples[:30])
    (out_dir / "stats.json").write_text(
        json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Sinh & lọc dataset chia tiền nhậu qua OpenRouter")
    parser.add_argument("--start-seed", type=int, default=0, help="Seed bắt đầu")
    parser.add_argument("--num-tasks", type=int, default=10, help="Số task (seed) cần chạy")
    parser.add_argument("--k", type=int, default=3, help="Số lượt chạy mỗi task")
    parser.add_argument(
        "--difficulty",
        choices=["easy", "medium", "hard"],
        default="medium",
        help="Độ khó màn chơi",
    )
    parser.add_argument("--out-dir", type=str, default="data", help="Thư mục lưu dataset")
    parser.add_argument("--delay", type=float, default=0.0, help="Nghỉ giữa các request (giây)")
    parser.add_argument("--workers", type=int, default=8, help="Số luồng gọi API song song")
    parser.add_argument("--model", type=str, default=None, help="Ghi đè OPENROUTER_MODEL trong .env")
    args = parser.parse_args()

    stats = run_generation(
        start_seed=args.start_seed,
        num_tasks=args.num_tasks,
        k=args.k,
        difficulty=args.difficulty,
        out_dir=Path(args.out_dir),
        delay=args.delay,
        model_override=args.model,
        workers=args.workers,
    )
    print("\n=== THỐNG KÊ ===")
    print(json.dumps(stats, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
