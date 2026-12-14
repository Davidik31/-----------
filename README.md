# Онлайн-платформа ДПО — учебные алгоритмы

Автор отчёта: Кулаев Д.А., ИКБО-22-24. Этапы 2–5.

## Состав

- `python/edu_platform.py` — А1 допуск, А2 тест, А3 проект/подпись/выдача, А4 отчёт.
- `python/test_edu_platform.py` — 28 тестов unittest.
- `python/benchmark.py` — воспроизводимые замеры (7 серий по 100 вызовов).
- `java/EducationPlatform.java` — объектная реализация Java 21.
- `java/EducationPlatformTest.java` — 35 явных проверок.
- `data/benchmark_inputs.json` — параметры детерминированных входов.
- `data/benchmark_results.csv`, `data/benchmark_environment.json` — результаты и среда.
- `docs/` — общий отчёт и схемы.

## Python 3.12+

Из корня проекта:

```text
python -m unittest discover -s python -p "test_*.py"
python python/edu_platform.py
python python/benchmark.py
```

Генерация данных выполняется перед измерением; она не включается во время вызова.
CSV при повторном запуске обновляется. Чтобы согласовать отчёт с новыми замерами,
обновите таблицу 8.3 и описание среды в разделе 8.6.

## Java 21

В PowerShell из корня:

```powershell
New-Item -ItemType Directory -Force java/build | Out-Null
javac -encoding UTF-8 -d java/build java/EducationPlatform.java java/EducationPlatformTest.java
java -cp java/build EducationPlatformTest
java -cp java/build EducationPlatform
```

Ожидается `OK: 35 checks`.

## Жизненный цикл документа

`draft` — подготовлен проект, номер зарезервирован, даты выдачи и пакета ФРДО нет.
`sign` вызывает внешний проверяющий подписи. При успехе состояние `signed`.
`issue` проверяет образование и даты; только затем записывается `issued` и пакет ФРДО.
Отказ не выдаёт документ и не создаёт запись выдачи. Проверки подготовки предшествуют
изменению счётчиков. Содержимое после подписи нельзя незаметно изменить.

Реальный криптопровайдер и передача в ФИС ФРДО не реализованы. В основной Java-
демонстрации проверяющий отклоняет подпись. Разрешающая заглушка только в тестах.
Python использует отпечаток для контроля изменения, а не для создания УКЭП.
Данные демонстрации условные; их нельзя использовать для оформления настоящих документов.

## SQLite

Из корня проекта выполните python db/check.py для 12 проверок в памяти.
Для записи в новый файл выполните python db/check.py new.sqlite3.
Готовая демонстрационная база db/example.sqlite3 содержит условные данные.
Схема находится в db/schema.sql. При каждом новом подключении включайте PRAGMA foreign_keys=ON.
Для просмотра прогресса выполните SELECT * FROM curriculum WHERE enrollment_id=1;
С базой связан расчёт допуска Python. Java работает в памяти.
