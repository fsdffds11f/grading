import sqlite3
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from gradebook import GradebookError, calculate_grades, initialize_database, load_input_file, replace_database


class GradeCalculationTests(unittest.TestCase):
    def test_attendance_boundaries_and_forced_f(self):
        frame = pd.DataFrame({
            "sid": ["a", "b", "c", "d", "e", "f"],
            "name": ["A", "B", "C", "D", "E", "F"],
            "dept": ["x"] * 6,
            "mid": [40] * 6,
            "fin": [40] * 6,
            "absent": [0, 1, 2, 4, 6, 0],
            "hw": [10, 10, 10, 10, 10, 0],
        })
        result = calculate_grades(frame).set_index("sid")
        self.assertEqual([result.loc[sid, "att"] for sid in "abcdef"], [10, 10, 8, 6, 0, 10])
        self.assertEqual(result.loc["e", "grade"], "F")
        self.assertEqual(result.loc["f", "grade"], "F")
        self.assertEqual(result.loc["a", "total"], 100)

    def test_competition_ranks_include_forced_f_and_tied_grades_stay_together(self):
        frame = pd.DataFrame({
            "sid": [str(i) for i in range(1, 9)],
            "name": [f"N{i}" for i in range(1, 9)],
            "dept": ["x"] * 8,
            "mid": [40, 40, 36, 36, 32, 28, 24, 20],
            "fin": [40, 40, 36, 36, 32, 28, 24, 20],
            "absent": [0] * 7 + [6],
            "hw": [10] * 8,
        })
        result = calculate_grades(frame).set_index("sid")
        self.assertEqual(result.loc["1", "rank"], 1)
        self.assertEqual(result.loc["2", "rank"], 1)
        self.assertEqual(result.loc["3", "rank"], 3)
        self.assertEqual(result.loc["8", "rank"], 8)
        self.assertEqual(result.loc["1", "grade"], result.loc["2", "grade"])

    def test_invalid_input_is_rejected(self):
        frame = pd.DataFrame({"sid": ["1"], "name": ["A"], "dept": ["x"], "mid": [41], "fin": [20], "absent": [0], "hw": [10]})
        with self.assertRaises(GradebookError):
            calculate_grades(frame)

    def test_duplicate_ids_are_rejected(self):
        frame = pd.DataFrame({"sid": ["1", "1"], "name": ["A", "B"], "dept": ["x", "x"], "mid": [20, 20], "fin": [20, 20], "absent": [0, 0], "hw": [10, 10]})
        with self.assertRaises(GradebookError):
            calculate_grades(frame)


class DatabaseTests(unittest.TestCase):
    def test_import_and_repeat_import_backup(self):
        frame = pd.DataFrame({"sid": ["1", "2"], "name": ["A", "B"], "dept": ["x", "x"], "mid": [30, 20], "fin": [30, 20], "absent": [0, 6], "hw": [10, 10]})
        data = calculate_grades(frame)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stat2030.db"
            initialize_database(path)
            replace_database(data, path, backup_existing=False)
            replace_database(data, path, backup_existing=True)
            with sqlite3.connect(path) as connection:
                count = connection.execute("SELECT COUNT(*) FROM grades").fetchone()[0]
                self.assertEqual(count, 2)
            self.assertTrue(list(Path(directory).glob("stat2030.db.*.bak")))

    def test_csv_loader_and_missing_name_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.csv"
            pd.DataFrame({"sid": ["1"], "dept": ["x"], "mid": [20], "fin": [20], "absent": [0], "hw": [10]}).to_csv(path, index=False)
            with self.assertRaises(GradebookError):
                load_input_file(path)


if __name__ == "__main__":
    unittest.main()
