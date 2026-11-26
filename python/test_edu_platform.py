import copy
from datetime import date
import unittest
from edu_platform import (check_admission, grade_test, validate_snils,
    new_registry, prepare_document, document_digest, sign_document,
    issue_document, group_report, demo_data)

D = date(2026, 11, 20)


def signed_fixture():
    modules, person, program = demo_data()
    registry = new_registry()
    document = prepare_document(person, program, check_admission(modules),
                                {"passed": True}, registry, D)["document"]
    return document, registry


class AdmissionTests(unittest.TestCase):
    def test_all_passed(self):
        self.assertTrue(check_admission(demo_data()[0])["admitted"])

    def test_weighted_progress(self):
        modules = [{"module_id": 1, "weight": 1, "completed": True, "score": 60},
                   {"module_id": 2, "weight": 3, "completed": False, "score": None}]
        self.assertEqual(check_admission(modules)["progress"], 25)

    def test_low_score_debt(self):
        module = [{"module_id": 1, "weight": 1, "completed": True, "score": 59}]
        self.assertEqual(check_admission(module)["debts"], [1])

    def test_empty_modules(self):
        self.assertFalse(check_admission([])["admitted"])

    def test_bad_weight(self):
        with self.assertRaises(ValueError):
            check_admission([{"module_id": 1, "weight": 0}])


class GradeTests(unittest.TestCase):
    def test_single(self):
        self.assertEqual(grade_test([{"question_id": 1, "type": "single",
            "points": 2, "correct": "a"}], {1: "a"})["percent"], 100)

    def test_text_normalization(self):
        self.assertTrue(grade_test([{"question_id": 1, "type": "text",
            "points": 1, "correct": ["Ёлка"]}], {1: "  ЕЛКА "})["passed"])

    def test_partial_multiple(self):
        self.assertEqual(grade_test([{"question_id": 1, "type": "multiple",
            "points": 4, "correct": ["a", "b"]}], {1: ["a"]})["score"], 2)

    def test_multiple_penalty(self):
        self.assertEqual(grade_test([{"question_id": 1, "type": "multiple",
            "points": 4, "correct": ["a", "b"]}], {1: ["a", "c"]})["score"], 0)

    def test_unknown_type_without_answer(self):
        with self.assertRaises(ValueError):
            grade_test([{"question_id": 1, "type": "wrong", "points": 1}], {})

    def test_empty_test_not_passed(self):
        self.assertFalse(grade_test([], {}, pass_threshold=0)["passed"])

    def test_empty_correct(self):
        with self.assertRaises(ValueError):
            grade_test([{"question_id": 1, "type": "multiple",
                         "points": 1, "correct": []}], {})


class SnilsTests(unittest.TestCase):
    def test_valid(self):
        self.assertTrue(validate_snils("112-233-445 95"))

    def test_invalid(self):
        self.assertFalse(validate_snils("11223344596"))
        self.assertFalse(validate_snils("123"))

    def test_letters_and_zero_denied(self):
        self.assertFalse(validate_snils("x11223344595"))
        self.assertFalse(validate_snils("00000000000"))


class DocumentTests(unittest.TestCase):
    def test_draft_has_no_issue_date_or_frdo(self):
        doc, registry = signed_fixture()
        self.assertEqual(doc["status"], "draft")
        self.assertIsNone(doc["issue_date"])
        self.assertEqual(registry["issued"], [])

    def test_unique_numbers_and_year(self):
        modules, person, program = demo_data()
        registry = new_registry()
        numbers = []
        for day in [D, D, date(2027, 1, 1)]:
            r = prepare_document(person, program, check_admission(modules),
                                 {"passed": True}, registry, day)
            numbers.append(r["document"]["reg_number"])
        self.assertEqual(numbers, ["ПК-2026-000001", "ПК-2026-000002", "ПК-2027-000001"])

    def test_prepare_denied_without_registry_change(self):
        modules, person, program = demo_data()
        registry = new_registry()
        before = copy.deepcopy(registry)
        person["snils"] = "bad"
        result = prepare_document(person, program, {"admitted": False},
                                  {"passed": False}, registry, D)
        self.assertEqual(len(result["errors"]), 3)
        self.assertEqual(before, registry)

    def test_import_collision_skipped(self):
        modules, person, program = demo_data()
        registry = new_registry()
        registry["numbers"].add("ПК-2026-000001")
        result = prepare_document(person, program, check_admission(modules),
                                  {"passed": True}, registry, D)
        self.assertEqual(result["document"]["reg_number"], "ПК-2026-000002")

    def test_unsigned_not_issued(self):
        doc, registry = signed_fixture()
        before = copy.deepcopy((doc, registry))
        self.assertFalse(issue_document(doc, registry, True, D)["ok"])
        self.assertEqual(before, (doc, registry))

    def test_failed_signature_no_changes(self):
        doc, _ = signed_fixture()
        before = copy.deepcopy(doc)
        self.assertFalse(sign_document(doc, "bad", lambda h, s: False, D)["ok"])
        self.assertEqual(before, doc)

    def test_signed_then_issued_once(self):
        doc, registry = signed_fixture()
        # Только тестовая заглушка, НЕ криптографическая проверка УКЭП.
        self.assertTrue(sign_document(doc, "TEST", lambda h, s: s == "TEST", D)["ok"])
        self.assertIsNone(doc["issue_date"])
        self.assertTrue(issue_document(doc, registry, True, D)["ok"])
        self.assertEqual(doc["status"], "issued")
        self.assertEqual(len(registry["issued"]), 1)
        self.assertFalse(issue_document(doc, registry, True, D)["ok"])

    def test_student_waits_for_education_confirmation(self):
        doc, registry = signed_fixture()
        doc["person"]["education_level"] = "студент СПО/ВО"
        sign_document(doc, "TEST", lambda h, s: True, D)
        self.assertFalse(issue_document(doc, registry, False, D)["ok"])
        self.assertEqual(doc["status"], "signed")
        self.assertEqual(registry["issued"], [])

    def test_edit_after_signature_denied(self):
        doc, registry = signed_fixture()
        sign_document(doc, "TEST", lambda h, s: True, D)
        doc["program_data"]["hours"] = 90
        self.assertFalse(issue_document(doc, registry, True, D)["ok"])

    def test_invalid_lifecycle_dates(self):
        doc, registry = signed_fixture()
        self.assertFalse(sign_document(doc, "TEST", lambda h, s: True,
                                       date(2026, 11, 19))["ok"])
        sign_document(doc, "TEST", lambda h, s: True, D)
        self.assertFalse(issue_document(doc, registry, True,
                                        date(2026, 11, 19))["ok"])


class GroupTests(unittest.TestCase):
    def test_summary_and_risks(self):
        modules, _, _ = demo_data()
        group = [{"listener_id": 1, "name": "A", "modules": modules,
                  "final": {"passed": True}},
                 {"listener_id": 2, "name": "B", "modules": [], "final": None},
                 {"listener_id": 3, "name": "C", "modules": modules, "final": None}]
        r = group_report(group)
        self.assertEqual(r["finished"], 1)
        self.assertEqual(r["completion_rate"], 33.3)
        self.assertEqual([x["name"] for x in r["at_risk"]], ["B"])
        self.assertEqual(r["rows"][2]["status"], "допущен к ИА")

    def test_final_with_debts_is_not_finished(self):
        r = group_report([{"listener_id": 1, "name": "A", "modules": [],
                           "final": {"passed": True}}])
        self.assertEqual(r["finished"], 0)

    def test_empty_group(self):
        self.assertEqual(group_report([])["avg_progress"], 0)


if __name__ == "__main__":
    unittest.main()
