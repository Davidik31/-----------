"""Учебное ядро платформы ДПО. Процедурная реализация, без внешних пакетов.

Подготовка проекта, проверка подписи и выдача являются разными операциями.
Криптографический провайдер УКЭП и отправка в ФИС ФРДО не реализованы.
"""
from datetime import date
import hashlib
import json
import re

MIN_MODULE_SCORE = 60
PASS_THRESHOLD = 70
RISK_PROGRESS = 50
DOC_TYPES = {"ПК": "Удостоверение о повышении квалификации",
             "ПП": "Диплом о профессиональной переподготовке"}
REQUIRED_PERSON_FIELDS = ("last_name", "first_name", "birth_date", "snils",
                          "education_level")


def check_admission(modules, min_score=MIN_MODULE_SCORE):
    if not 0 <= min_score <= 100:
        raise ValueError("Порог должен быть от 0 до 100")
    if not modules:
        return {"progress": 0.0, "admitted": False, "debts": []}
    total_weight = done_weight = 0
    debts = []
    for module in modules:
        if module["weight"] <= 0:
            raise ValueError("Вес модуля должен быть положительным")
        score = module.get("score")
        if score is not None and not 0 <= score <= 100:
            raise ValueError("Балл вне диапазона 0–100")
        total_weight += module["weight"]
        if module["completed"]:
            done_weight += module["weight"]
        if not module["completed"] or score is None or score < min_score:
            debts.append(module["module_id"])
    return {"progress": round(100 * done_weight / total_weight, 1),
            "admitted": not debts, "debts": debts}


def _normalize(value):
    return " ".join(str(value).lower().replace("ё", "е").split())


def grade_test(questions, answers, pass_threshold=PASS_THRESHOLD):
    if not 0 <= pass_threshold <= 100:
        raise ValueError("Некорректный порог")
    maximum = earned = 0.0
    details = []
    ids = set()
    for question in questions:
        qid = question["question_id"]
        if qid in ids:
            raise ValueError("Повторный идентификатор вопроса")
        ids.add(qid)
        kind = question["type"]
        if kind not in ("single", "multiple", "text"):
            raise ValueError("Неизвестный тип вопроса")
        points = question["points"]
        if points <= 0:
            raise ValueError("Стоимость вопроса должна быть положительной")
        correct = question["correct"]
        if kind in ("multiple", "text") and not correct:
            raise ValueError("Нет эталонных ответов")
        given = answers.get(qid)
        got = 0.0
        if given is not None:
            if kind == "single":
                got = points if given == correct else 0.0
            elif kind == "multiple":
                choices, etalons = set(given), set(correct)
                got = points * max(0, (len(choices & etalons)
                                      - len(choices - etalons)) / len(etalons))
            else:
                got = points if _normalize(given) in {
                    _normalize(e) for e in correct} else 0.0
        maximum += points
        earned += got
        details.append((qid, round(got, 2)))
    raw_percent = 100 * earned / maximum if maximum else 0.0
    return {"score": round(earned, 2), "max": maximum,
            "percent": round(raw_percent, 1),
            "passed": maximum > 0 and raw_percent >= pass_threshold,
            "details": details}


def validate_snils(snils):
    value = str(snils)
    if not re.fullmatch(r"(?:[0-9]{11}|[0-9]{3}-[0-9]{3}-[0-9]{3} [0-9]{2})", value):
        return False
    digits = re.sub(r"[^0-9]", "", value)
    number, control = int(digits[:9]), int(digits[9:])
    if not number:
        return False
    if number <= 1001998:
        return True
    checksum = sum(int(v) * (9 - i) for i, v in enumerate(digits[:9]))
    expected = checksum if checksum < 100 else checksum % 101
    if expected in (100, 101):
        expected = 0
    return expected == control


def new_registry():
    return {"numbers": set(), "last_seq_by_year": {}, "issued": []}


def _error(*messages):
    return {"ok": False, "errors": list(messages)}


def prepare_document(person, program, admission, final_result, registry,
                     prepared_date=None):
    """A3. Проверяет условия и резервирует номер проекта, но не выдаёт его."""
    day = prepared_date or date.today()
    errors = ["Не заполнено поле: " + field for field in REQUIRED_PERSON_FIELDS
              if not person.get(field)]
    if person.get("education_level") not in ("СПО", "ВО", "студент СПО/ВО"):
        errors.append("Нет допустимых сведений об образовании")
    if person.get("snils") and not validate_snils(person["snils"]):
        errors.append("Некорректный СНИЛС")
    if not admission.get("admitted"):
        errors.append("Есть задолженности по модулям")
    if not final_result.get("passed"):
        errors.append("Итоговая аттестация не пройдена")
    if program.get("kind") not in DOC_TYPES:
        errors.append("Неизвестный вид программы")
    if not program.get("title") or program.get("hours", 0) <= 0:
        errors.append("Некорректные сведения о программе")
    if errors:
        return {"ok": False, "errors": errors}
    sequence = registry["last_seq_by_year"].get(day.year, 0)
    while True:
        sequence += 1
        number = f'{program["kind"]}-{day.year}-{sequence:06d}'
        if number not in registry["numbers"]:
            break
    # Все проверки завершены до изменения реестра.
    document = {"reg_number": number, "status": "draft",
                "prepared_date": day.isoformat(), "signed_at": None,
                "issue_date": None, "signature": None, "signed_digest": None,
                "person": dict(person), "program_data": dict(program),
                "doc_type": DOC_TYPES[program["kind"]]}
    registry["last_seq_by_year"][day.year] = sequence
    registry["numbers"].add(number)
    return {"ok": True, "document": document, "frdo": None}


def document_digest(document):
    """Отпечаток содержимого; не является электронной подписью."""
    data = {key: document[key] for key in
            ("reg_number", "prepared_date", "person", "program_data", "doc_type")}
    return hashlib.sha256(json.dumps(data, sort_keys=True,
                                    ensure_ascii=False).encode()).hexdigest()


def sign_document(document, signature, verifier, signed_date=None):
    """verifier(digest, signature) должен проверять подпись внешним провайдером."""
    day = signed_date or date.today()
    if document["status"] != "draft":
        return _error("Подписать можно только проект")
    if day.isoformat() < document["prepared_date"]:
        return _error("Подпись раньше подготовки")
    digest = document_digest(document)
    if not signature or not verifier(digest, signature):
        return _error("Подпись не подтверждена")
    document.update(status="signed", signature=signature,
                    signed_at=day.isoformat(), signed_digest=digest)
    return {"ok": True, "document": document}


def issue_document(document, registry, education_confirmed, issue_date=None):
    """Выдаёт только подписанный проект; затем формирует учебный пакет ФРДО."""
    day = issue_date or date.today()
    if document["status"] != "signed":
        return _error("Выдача доступна только после подписи")
    if document_digest(document) != document["signed_digest"]:
        return _error("Содержимое изменено после подписания")
    if not education_confirmed:
        return _error("Ожидается подтверждение документа о СПО/ВО")
    if day.isoformat() < document["signed_at"]:
        return _error("Выдача раньше подписи")
    person, program = document["person"], document["program_data"]
    frdo = {"РегистрационныйНомер": document["reg_number"],
            "ФамилияПолучателя": person["last_name"],
            "ИмяПолучателя": person["first_name"],
            "СНИЛС": person["snils"], "ДатаВыдачи": day.isoformat(),
            "ВидДокумента": document["doc_type"],
            "НаименованиеПрограммы": program["title"],
            "СрокОбученияЧасов": program["hours"]}
    document.update(status="issued", issue_date=day.isoformat())
    registry["issued"].append(dict(frdo))
    return {"ok": True, "document": document, "frdo": frdo}


def group_report(group, risk_progress=RISK_PROGRESS):
    rows, at_risk = [], []
    finished = 0
    progress_sum = 0.0
    for listener in group:
        admission = check_admission(listener["modules"])
        final = listener.get("final")
        status = ("завершил" if admission["admitted"] and final
                  and final["passed"] else "допущен к ИА"
                  if admission["admitted"] else "обучается")
        finished += status == "завершил"
        progress_sum += admission["progress"]
        row = {"listener_id": listener["listener_id"], "name": listener["name"],
               "progress": admission["progress"],
               "debts": len(admission["debts"]), "status": status}
        rows.append(row)
        if row["progress"] < risk_progress and status != "завершил":
            at_risk.append(row)
    at_risk.sort(key=lambda row: (row["progress"], row["name"]))
    count = len(group)
    return {"listeners": count, "finished": finished, "rows": rows,
            "at_risk": at_risk,
            "avg_progress": round(progress_sum / count, 1) if count else 0,
            "completion_rate": round(100 * finished / count, 1) if count else 0}


def demo_data():
    modules = [{"module_id": "M1", "weight": 2, "completed": True, "score": 85},
               {"module_id": "M2", "weight": 3, "completed": True, "score": 74}]
    person = {"last_name": "Тестовый", "first_name": "Слушатель",
              "birth_date": "1990-04-12", "snils": "112-233-445 95",
              "education_level": "ВО"}
    program = {"program_id": 7, "title": "Основы Python", "kind": "ПК", "hours": 72}
    return modules, person, program


def _demo():
    modules, person, program = demo_data()
    admission = check_admission(modules)
    final = grade_test([{"question_id": 1, "type": "single", "points": 10,
                         "correct": "b"}], {1: "b"})
    registry = new_registry()
    result = prepare_document(person, program, admission, final, registry,
                              date(2026, 11, 20))
    document = result["document"]
    print("А1:", admission)
    print("А2:", final)
    print("Проект:", document["status"], "Дата выдачи:", document["issue_date"])
    print("Попытка выдачи до подписи:", issue_document(document, registry, True))
    print("Реальная УКЭП не подключена; проект остаётся в статусе draft.")
    print("А4:", group_report([{"listener_id": 1, "name": "Тестовый",
                               "modules": modules, "final": final}]))


if __name__ == "__main__":
    _demo()
