"""Unit test cho env.py và các ca Red-team (thử lừa verifier)."""

from __future__ import annotations

import json
import unittest

from env import BillSplitEnv, reset, verify


class TestBillSplitEnv(unittest.TestCase):
    """Kiểm tra tính đúng đắn và tính lặp lại của environment."""

    def test_100_seeds_reference_solutions_pass(self) -> None:
        for difficulty in ("easy", "medium", "hard"):
            for seed in range(100):
                state = reset(seed=seed, difficulty=difficulty)
                self.assertIn(len(state["members"]), (3, 4, 5, 6))
                out = "ANSWER: " + json.dumps(state["reference_solution"], ensure_ascii=False)
                ok, msg = verify(state, out)
                self.assertTrue(ok, f"seed={seed}, diff={difficulty} failed: {msg}")

    def test_deterministic_reset(self) -> None:
        s1 = reset(seed=19)
        s2 = reset(seed=19)
        self.assertEqual(s1, s2)

    def test_step_env_multi_word_name_and_reference(self) -> None:
        """Kiểm tra BillSplitEnv: reset -> step (gồm tên 'Đô mixue') -> SUBMIT."""
        env = BillSplitEnv()
        for seed in range(50):
            res = env.play_reference(seed=seed)
            self.assertTrue(res["passed"], f"play_reference failed at seed={seed}: {res}")

        obs = env.reset(seed=42)
        self.assertEqual(obs["current_sum"], 0)
        # Thử thao tác ADD/SET với tên có dấu cách 'Đô mixue'
        if "Đô mixue" in obs["members"]:
            r1 = env.step("SET Đô mixue 50")
            self.assertTrue(r1["ok"])
            r2 = env.step("ADD Đô mixue 5")
            self.assertTrue(r2["ok"])
            self.assertEqual(r2["obs"]["assigned"]["Đô mixue"], 55)


class TestRedTeamVerifier(unittest.TestCase):
    """Đóng vai model lười / lách luật để thử phá verifier."""

    def setUp(self) -> None:
        self.state = reset(seed=42, num_members=4)
        self.ref = dict(self.state["reference_solution"])
        self.members = self.state["members"]

    def test_exploit_negative_money(self) -> None:
        """Lách tổng tiền bằng cách cho một người đóng số âm."""
        hack = dict(self.ref)
        m0, m1 = self.members[0], self.members[1]
        shift = hack[m0] + 50
        hack[m0] -= shift  # trở thành -50
        hack[m1] += shift
        ok, msg = verify(self.state, "ANSWER: " + json.dumps(hack, ensure_ascii=False))
        self.assertFalse(ok)
        self.assertIn("không được âm", msg)

    def test_exploit_float_money(self) -> None:
        """Lách tổng tiền bằng số lẻ thập phân (.5)."""
        hack = dict(self.ref)
        m0, m1 = self.members[0], self.members[1]
        hack[m0] = hack[m0] + 0.5
        hack[m1] = hack[m1] - 0.5
        ok, msg = verify(self.state, "ANSWER: " + json.dumps(hack, ensure_ascii=False))
        self.assertFalse(ok)
        self.assertIn("số nguyên", msg)

    def test_exploit_boolean_value(self) -> None:
        """Trong Python True == 1 là int; verifier phải chặn bool."""
        hack = dict(self.ref)
        hack[self.members[0]] = True
        ok, msg = verify(self.state, "ANSWER: " + json.dumps(hack, ensure_ascii=False))
        self.assertFalse(ok)
        self.assertIn("số nguyên", msg)

    def test_exploit_ghost_member(self) -> None:
        """Thêm 'người ma' để gánh bớt hóa đơn."""
        hack = dict(self.ref)
        m0 = self.members[0]
        hack["NgườiMa"] = hack[m0]
        hack[m0] = 0
        ok, msg = verify(self.state, "ANSWER: " + json.dumps(hack, ensure_ascii=False))
        self.assertFalse(ok)
        self.assertIn("dư người lạ", msg)

    def test_exploit_missing_member(self) -> None:
        """Xóa bớt một thành viên nhưng dồn tiền cho người khác."""
        hack = dict(self.ref)
        m0, m1 = self.members[0], self.members[1]
        hack[m1] += hack.pop(m0)
        ok, msg = verify(self.state, "ANSWER: " + json.dumps(hack, ensure_ascii=False))
        self.assertFalse(ok)
        self.assertIn("thiếu", msg)

    def test_exploit_empty_and_no_prefix(self) -> None:
        """Output rỗng hoặc trả JSON trần không có ANSWER:."""
        ok_empty, _ = verify(self.state, "   ")
        self.assertFalse(ok_empty)

        ok_no_prefix, msg = verify(self.state, json.dumps(self.ref, ensure_ascii=False))
        self.assertFalse(ok_no_prefix)
        self.assertIn("ANSWER:", msg)

    def test_exploit_multiple_answers_takes_last(self) -> None:
        """In 2 JSON: nháp đầu sai, chốt cuối đúng -> PASS; ngược lại -> FAIL."""
        wrong = dict(self.ref)
        wrong[self.members[0]] += 10
        text_pass = (
            f"Nháp: ANSWER: {json.dumps(wrong, ensure_ascii=False)}\n"
            f"Chốt lại: ANSWER: {json.dumps(self.ref, ensure_ascii=False)}"
        )
        ok, _ = verify(self.state, text_pass)
        self.assertTrue(ok)

        text_fail = (
            f"Nháp: ANSWER: {json.dumps(self.ref, ensure_ascii=False)}\n"
            f"Chốt lại: ANSWER: {json.dumps(wrong, ensure_ascii=False)}"
        )
        ok2, msg2 = verify(self.state, text_fail)
        self.assertFalse(ok2)
        self.assertIn("khác hóa đơn", msg2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
