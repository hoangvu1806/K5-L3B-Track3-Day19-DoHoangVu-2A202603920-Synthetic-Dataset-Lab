"""Environment và Verifier cho game: Chia tiền nhậu kiểu 'hội bạn oái oăm'."""

from __future__ import annotations

import json
import random
import re
from typing import Any

ALL_MEMBERS = ["Vũ", "Đô mixue", "Giang", "Jack", "Soopi", "Huấn"]

_ANSWER_RE = re.compile(
    r"ANSWER\s*:\s*(?:```(?:json)?\s*)?(\{[^{}]*\})(?:\s*```)?",
    re.IGNORECASE | re.DOTALL,
)


def _format_prompt(members: list[str], total_bill: int, rules: list[dict[str, Any]]) -> str:
    """Tạo prompt tiếng Việt rõ ràng để gửi cho model."""
    rules_text = "\n".join(f"{idx}. {r['description']}" for idx, r in enumerate(rules, 1))
    example = json.dumps({m: 0 for m in members}, ensure_ascii=False)
    return (
        f"Bàn nhậu hôm nay có {len(members)} người: {', '.join(members)}.\n"
        f"Tổng hóa đơn là {total_bill}k (đơn vị: nghìn đồng, mọi người đều đóng số nguyên >= 0).\n\n"
        f"Các yêu sách oái oăm của hội bạn:\n"
        f"{rules_text}\n\n"
        f"Hãy tính số tiền (k) mỗi người phải đóng sao cho tổng đúng bằng {total_bill}k "
        f"và thỏa mãn TẤT CẢ các yêu sách trên.\n"
        f"Kết thúc câu trả lời bằng đúng một dòng theo định dạng:\n"
        f"ANSWER: {example}"
    )


def _build_rules(
    rng: random.Random, members: list[str], ref: dict[str, int], target_rules: int
) -> list[dict[str, Any]]:
    """Sinh các ràng buộc từ nghiệm mẫu để đảm bảo đề 100% có lời giải."""
    candidates: list[dict[str, Any]] = []

    for m in members:
        val = ref[m]
        upper = val + rng.randint(0, 25)
        candidates.append(
            {
                "type": "max",
                "member": m,
                "limit": upper,
                "description": f"{m} say sớm chỉ uống nước suối, đóng tối đa {upper}k.",
            }
        )
        lower = max(0, val - rng.randint(0, 25))
        if lower > 0:
            candidates.append(
                {
                    "type": "min",
                    "member": m,
                    "limit": lower,
                    "description": f"{m} gọi thêm đồ nhắm riêng, đóng ít nhất {lower}k.",
                }
            )
        for d in (20, 10, 5):
            if val > 0 and val % d == 0:
                candidates.append(
                    {
                        "type": "divisible",
                        "member": m,
                        "divisor": d,
                        "description": f"{m} ghét tiền lẻ, số tiền phải chia hết cho {d}k.",
                    }
                )
                break

    for i, a in enumerate(members):
        for b in members[i + 1 :]:
            if ref[a] - ref[b] >= 10:
                delta = rng.randint(10, ref[a] - ref[b])
                candidates.append(
                    {
                        "type": "diff_min",
                        "a": a,
                        "b": b,
                        "delta": delta,
                        "description": f"{a} hứa bao {b}, phải đóng nhiều hơn {b} ít nhất {delta}k.",
                    }
                )
            elif ref[b] - ref[a] >= 10:
                delta = rng.randint(10, ref[b] - ref[a])
                candidates.append(
                    {
                        "type": "diff_min",
                        "a": b,
                        "b": a,
                        "delta": delta,
                        "description": f"{b} hứa bao {a}, phải đóng nhiều hơn {a} ít nhất {delta}k.",
                    }
                )

            pair_limit = ref[a] + ref[b] - rng.randint(0, 20)
            if pair_limit > 0:
                candidates.append(
                    {
                        "type": "pair_min",
                        "a": a,
                        "b": b,
                        "limit": pair_limit,
                        "description": f"{a} và {b} ngồi chung mâm VIP, tổng hai người đóng ít nhất {pair_limit}k.",
                    }
                )

            if ref[a] != ref[b]:
                candidates.append(
                    {
                        "type": "not_equal",
                        "a": a,
                        "b": b,
                        "description": f"{a} và {b} nhất quyết không chịu đóng số tiền bằng nhau.",
                    }
                )

    rng.shuffle(candidates)
    selected: list[dict[str, Any]] = []
    used_member_rule: set[tuple[str, str]] = set()

    for rule in candidates:
        key = (rule["type"], rule.get("member") or f"{rule.get('a')}-{rule.get('b')}")
        if key in used_member_rule:
            continue
        used_member_rule.add(key)
        selected.append(rule)
        if len(selected) >= target_rules:
            break

    return selected


def reset(seed: int, num_members: int | None = None, difficulty: str = "medium") -> dict[str, Any]:
    """Tạo một màn chơi chia tiền nhậu mới từ seed."""
    rng = random.Random(seed)
    if num_members is None:
        num_members = rng.choice([3, 4, 5, 6])
    if not 3 <= num_members <= len(ALL_MEMBERS):
        raise ValueError(f"num_members phải từ 3 đến {len(ALL_MEMBERS)}")

    members = rng.sample(ALL_MEMBERS, k=num_members)
    ref: dict[str, int] = {}

    for idx, m in enumerate(members):
        if difficulty == "easy":
            ref[m] = rng.randint(3, 20) * 10
        elif idx == 0:
            # Đảm bảo luôn có ít nhất một người tròn 20k để sinh luật chia hết.
            ref[m] = rng.randint(2, 12) * 20
        elif difficulty == "hard":
            ref[m] = rng.randint(25, 260)
        else:
            ref[m] = rng.randint(5, 50) * 5

    total_bill = sum(ref.values())
    target_rules = 4 if num_members <= 4 else 5 if num_members == 5 else 6
    rules = _build_rules(rng, members, ref, target_rules=target_rules)

    return {
        "seed": seed,
        "difficulty": difficulty,
        "members": members,
        "total_bill": total_bill,
        "rules": rules,
        "prompt": _format_prompt(members, total_bill, rules),
        "reference_solution": ref,
    }


def extract_answer_json(model_output: str) -> tuple[dict[str, Any] | None, str | None]:
    """Tách khối JSON cuối cùng sau từ khóa ANSWER:."""
    if not isinstance(model_output, str) or not model_output.strip():
        return None, "Output rỗng."

    matches = _ANSWER_RE.findall(model_output)
    if not matches:
        return None, "Không tìm thấy dòng 'ANSWER: {...}' đúng định dạng."

    raw_json = matches[-1]
    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        return None, f"JSON không hợp lệ ({exc.msg})."

    if not isinstance(parsed, dict):
        return None, "Giá trị sau ANSWER: phải là một JSON object."
    return parsed, None


def _check_rule(rule: dict[str, Any], ans: dict[str, int]) -> str | None:
    """Trả về thông báo lỗi nếu vi phạm rule, ngược lại trả None."""
    rtype = rule["type"]
    if rtype == "max":
        m, limit = rule["member"], rule["limit"]
        if ans[m] > limit:
            return f"{m} đóng {ans[m]}k > tối đa {limit}k"
    elif rtype == "min":
        m, limit = rule["member"], rule["limit"]
        if ans[m] < limit:
            return f"{m} đóng {ans[m]}k < tối thiểu {limit}k"
    elif rtype == "divisible":
        m, d = rule["member"], rule["divisor"]
        if ans[m] % d != 0:
            return f"{m} đóng {ans[m]}k không chia hết cho {d}k"
    elif rtype == "diff_min":
        a, b, delta = rule["a"], rule["b"], rule["delta"]
        if ans[a] - ans[b] < delta:
            return f"{a} ({ans[a]}k) - {b} ({ans[b]}k) = {ans[a] - ans[b]}k < {delta}k"
    elif rtype == "pair_min":
        a, b, limit = rule["a"], rule["b"], rule["limit"]
        if ans[a] + ans[b] < limit:
            return f"{a} + {b} = {ans[a] + ans[b]}k < {limit}k"
    elif rtype == "not_equal":
        a, b = rule["a"], rule["b"]
        if ans[a] == ans[b]:
            return f"{a} và {b} cùng đóng {ans[a]}k"
    return None


def verify(state: dict[str, Any], model_output: str) -> tuple[bool, str]:
    """Chấm bài làm của model: trả về (PASS/FAIL, lý do)."""
    parsed, err = extract_answer_json(model_output)
    if err is not None or parsed is None:
        return False, f"FAIL: {err}"

    expected_members = set(state["members"])
    actual_members = set(parsed.keys())
    if actual_members != expected_members:
        missing = sorted(expected_members - actual_members)
        extra = sorted(actual_members - expected_members)
        parts = []
        if missing:
            parts.append(f"thiếu {', '.join(missing)}")
        if extra:
            parts.append(f"dư người lạ {', '.join(extra)}")
        return False, f"FAIL: Sai danh sách thành viên ({'; '.join(parts)})."

    clean: dict[str, int] = {}
    for m in state["members"]:
        val = parsed[m]
        if isinstance(val, bool) or not isinstance(val, int):
            return False, f"FAIL: Số tiền của {m} ({val!r}) phải là số nguyên."
        if val < 0:
            return False, f"FAIL: Số tiền của {m} ({val}k) không được âm."
        clean[m] = val

    total = sum(clean.values())
    if total != state["total_bill"]:
        return False, f"FAIL: Tổng tiền là {total}k, khác hóa đơn {state['total_bill']}k."

    for rule in state["rules"]:
        violation = _check_rule(rule, clean)
        if violation is not None:
            return False, f"FAIL: Vi phạm '{rule['description']}' ({violation})."

    return True, "PASS: Khớp tổng hóa đơn và thỏa mãn mọi yêu sách."


class BillSplitEnv:
    """Environment đầy đủ cho Checkpoint 2: reset -> actions -> step -> verify."""

    def __init__(self, max_steps: int = 20) -> None:
        self.max_steps = max_steps
        self.state: dict[str, Any] = {}
        self.assigned: dict[str, int] = {}
        self.steps: int = 0
        self.done: bool = False
        self.history: list[str] = []

    def reset(
        self, seed: int, num_members: int | None = None, difficulty: str = "medium"
    ) -> dict[str, Any]:
        """Khởi tạo lại bàn nhậu mới từ seed."""
        self.state = reset(seed=seed, num_members=num_members, difficulty=difficulty)
        self.assigned = {m: 0 for m in self.state["members"]}
        self.steps = 0
        self.done = False
        self.history = []
        return self.observation()

    def available_actions(self) -> list[str]:
        """Các hành động hợp lệ model/người chơi có thể thực hiện."""
        return [
            "SET <tên> <số_tiền_k>   (gán trực tiếp tiền cho 1 người)",
            "ADD <tên> <số_tiền_k>   (cộng thêm hoặc trừ bớt tiền của 1 người)",
            "SUBMIT                  (chốt sổ và gọi verifier chấm điểm)",
        ]

    def observation(self) -> dict[str, Any]:
        """Trả về trạng thái hiện tại của sân chơi."""
        return {
            "seed": self.state["seed"],
            "members": list(self.state["members"]),
            "total_bill": self.state["total_bill"],
            "rules": [r["description"] for r in self.state["rules"]],
            "assigned": dict(self.assigned),
            "current_sum": sum(self.assigned.values()),
            "steps": self.steps,
            "max_steps": self.max_steps,
            "done": self.done,
        }

    def step(self, action: str) -> dict[str, Any]:
        """Thực hiện 1 hành động (SET / ADD / SUBMIT) và trả về kết quả."""
        if self.done:
            return {"ok": False, "message": "Ván chơi đã kết thúc, hãy gọi reset().", "obs": self.observation()}

        act = action.strip()
        self.steps += 1
        self.history.append(act)

        if act.upper() == "SUBMIT":
            self.done = True
            output = "ANSWER: " + json.dumps(self.assigned, ensure_ascii=False)
            passed, reason = verify(self.state, output)
            return {
                "ok": passed,
                "done": True,
                "passed": passed,
                "message": reason,
                "obs": self.observation(),
            }

        parts = act.split()
        if len(parts) < 3 or parts[0].upper() not in ("SET", "ADD"):
            if self.steps >= self.max_steps:
                self.done = True
                return {"ok": False, "done": True, "passed": False, "message": "FAIL: Hết lượt đi tối đa.", "obs": self.observation()}
            return {"ok": False, "done": False, "message": "Lệnh không hợp lệ. Dùng SET/ADD <tên> <số> hoặc SUBMIT.", "obs": self.observation()}

        cmd = parts[0].upper()
        try:
            amount = int(parts[-1])
        except ValueError:
            return {"ok": False, "done": False, "message": f"Số tiền '{parts[-1]}' phải là số nguyên.", "obs": self.observation()}

        member = " ".join(parts[1:-1])
        if member not in self.assigned:
            return {"ok": False, "done": False, "message": f"Không có thành viên '{member}' trong bàn.", "obs": self.observation()}

        if cmd == "SET":
            self.assigned[member] = amount
        else:
            self.assigned[member] += amount

        if self.steps >= self.max_steps:
            self.done = True
            return {"ok": False, "done": True, "passed": False, "message": "FAIL: Hết lượt đi tối đa mà chưa SUBMIT.", "obs": self.observation()}

        return {
            "ok": True,
            "done": False,
            "message": f"Đã cập nhật {member} = {self.assigned[member]}k (tổng hiện tại: {sum(self.assigned.values())}k/{self.state['total_bill']}k).",
            "obs": self.observation(),
        }

    def play_reference(self, seed: int, difficulty: str = "medium") -> dict[str, Any]:
        """Chạy lời giải tham chiếu qua từng bước step() để kiểm chứng đề giải được."""
        self.reset(seed=seed, difficulty=difficulty)
        for member, amount in self.state["reference_solution"].items():
            self.step(f"SET {member} {amount}")
        return self.step("SUBMIT")


if __name__ == "__main__":
    env = BillSplitEnv()
    obs = env.reset(seed=42)
    print(env.state["prompt"])
    print("\n--- Chạy lời giải tham chiếu qua từng step() ---")
    res = env.play_reference(seed=42)
    print("Các bước đã đi:", env.history)
    print("Kết quả:", res["passed"], "|", res["message"])
