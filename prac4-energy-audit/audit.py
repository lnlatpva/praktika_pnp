from pathlib import Path
from typing import Any
from loader import FLOOR_ID, KNOWN_ROOMS, N, load_meters

Record = dict[str, Any]

# Индивидуальные нормативы
POWER_MAX: float = 6.0 + 0.5 * (N % 8)
WATER_MAX: float = 40.0 + 5.0 * (N % 6)
TEMP_MIN: float = 18.0
TEMP_MAX: float = 25.0 + float(N % 4)

K_SIGMA: float = 2.5 + 0.5 * (N % 2)

def median(values: list[float]) -> float:
    """Расчёт медианы без изменения исходного списка."""

    if not values:
        raise ValueError("Список значений пуст")

    ordered = sorted(values)
    mid = len(ordered) // 2

    if len(ordered) % 2 == 1:
        return ordered[mid]

    return (ordered[mid - 1] + ordered[mid]) / 2

def insertion_sort_desc(
    pairs: list[tuple[str, int]]
) -> list[tuple[str, int]]:
    """Сортировка вставками по убыванию нарушений."""

    res = list(pairs)

    for i in range(1, len(res)):
        cur = res[i]
        j = i - 1

        while j >= 0 and res[j][1] < cur[1]:
            res[j + 1] = res[j]
            j -= 1

        res[j + 1] = cur

    return res

def binary_search(
    sorted_rooms: list[str],
    target: str
) -> int:
    """Бинарный поиск аудитории за O(log n)."""

    left = 0
    right = len(sorted_rooms) - 1

    while left <= right:

        mid = (left + right) // 2

        if sorted_rooms[mid] == target:
            return mid

        if sorted_rooms[mid] < target:
            left = mid + 1
        else:
            right = mid - 1

    return -1

def find_sigma_outliers(
    records: list[Record],
    k: float
) -> list[str]:
    """Поиск статистических выбросов по правилу k * sigma."""

    by_room: dict[str, list[Record]] = {}

    for rec in records:
        by_room.setdefault(
            rec["room_id"], []
        ).append(rec)

    alerts: list[str] = []

    for room in sorted(by_room):

        vals = [
            rec["power_kwh"]
            for rec in by_room[room]
        ]

        avg = sum(vals) / len(vals)

        sigma = (
            sum((v - avg) ** 2 for v in vals)
            / len(vals)
        ) ** 0.5

        if sigma == 0:
            continue

        for rec in by_room[room]:

            z = (rec["power_kwh"] - avg) / sigma

            if abs(z) > k:

                alerts.append(
                    f"{rec['timestamp']} "
                    f"ауд. {room}: "
                    f"{rec['power_kwh']:.2f} кВт·ч "
                    f"(z={z:.1f})"
                )

    return alerts

def find_violations(
    records: list[Record]
) -> list[Record]:
    """Поиск нарушений установленных нормативов."""

    violations: list[Record] = []

    for rec in records:

        if rec["power_kwh"] > POWER_MAX:

            violations.append({
                **rec,
                "type": "СВЕТ_ПЕРЕРАСХОД",
                "val": rec["power_kwh"]
            })

        if rec["water_l"] > WATER_MAX:

            violations.append({
                **rec,
                "type": "ВОДА_ПРОТЕЧКА",
                "val": rec["water_l"]
            })

        if not TEMP_MIN <= rec["temp_c"] <= TEMP_MAX:

            violations.append({
                **rec,
                "type": "ТЕМП_НАРУШЕНИЕ",
                "val": rec["temp_c"]
            })

    return violations

def build_report(
    records: list[Record],
    err_cnt: int,
    violations: list[Record]
) -> str:
    """Формирование итогового акта энергоаудита."""

    by_room: dict[str, list[Record]] = {}

    for rec in records:

        by_room.setdefault(
            rec["room_id"], []
        ).append(rec)

    counts: dict[str, int] = {}

    for violation in violations:

        room = violation["room_id"]

        counts[room] = counts.get(room, 0) + 1

    lines = [
        "=" * 70,
        "АКТ ЭНЕРГОАУДИТА КОРПУСА №12 УГНТУ",
        f"Блок: {FLOOR_ID}",
        f"Вариант Б | N = {N}",
        "=" * 70,
        "",
        "ИНДИВИДУАЛЬНЫЕ НОРМАТИВЫ:",
        f"Электроэнергия: до {POWER_MAX} кВт·ч",
        f"Вода: до {WATER_MAX} л/ч",
        f"Температура: {TEMP_MIN}–{TEMP_MAX} °C",
        f"Коэффициент K_SIGMA: {K_SIGMA}",
        "",
        "1. ЗАГРУЗКА CSV",
        f"Принято строк: {len(records)}",
        f"Отклонено строк: {err_cnt}",
        "",
        "2. СВОДКА ПО АУДИТОРИЯМ",
    ]

    for room in sorted(KNOWN_ROOMS):

        room_records = by_room.get(room, [])

        if not room_records:
            lines.append(f"Ауд. {room}: нет данных")
            continue

        pwr = [
            rec["power_kwh"]
            for rec in room_records
        ]

        wtr = [
            rec["water_l"]
            for rec in room_records
        ]

        tmp = [
            rec["temp_c"]
            for rec in room_records
        ]

        lines.append(
            f"Ауд. {room}: "
            f"свет ср. {sum(pwr) / len(pwr):.2f} / "
            f"мед. {median(pwr):.2f} кВт·ч | "
            f"вода {sum(wtr):.1f} л | "
            f"T {min(tmp):.1f}..{max(tmp):.1f} °C"
        )

    # Собственная сортировка вставками
    ranking = insertion_sort_desc(
        list(counts.items())
    )

    lines.append("")
    lines.append(
        "3. РЕЙТИНГ НАРУШЕНИЙ "
        f"(всего: {len(violations)})"
    )

    if not ranking:
        lines.append("Нарушений не обнаружено")

    for idx, (room, cnt) in enumerate(
        ranking, start=1
    ):

        types = sorted({
            v["type"]
            for v in violations
            if v["room_id"] == room
        })

        lines.append(
            f"{idx}. Ауд. {room} — "
            f"{cnt} нарушений "
            f"({', '.join(types)})"
        )

    # Формирование множеств
    pwr_set = {
        v["room_id"]
        for v in violations
        if v["type"] == "СВЕТ_ПЕРЕРАСХОД"
    }

    tmp_set = {
        v["room_id"]
        for v in violations
        if v["type"] == "ТЕМП_НАРУШЕНИЕ"
    }

    water_set = {
        v["room_id"]
        for v in violations
        if v["type"] == "ВОДА_ПРОТЕЧКА"
    }

    # Объединение всех проблемных аудиторий
    all_bad = pwr_set | tmp_set | water_set

    # Пересечение света и температуры
    power_and_temp = pwr_set & tmp_set

    # Аудитории с данными, но без нарушений
    good_rooms = set(by_room) - all_bad

    lines.extend([
        "",
        "4. ВЫБОРКИ НА МНОЖЕСТВАХ (set)",
        f"Перерасход света: "
        f"{sorted(pwr_set) or 'нет'}",
        f"Протечки воды: "
        f"{sorted(water_set) or 'нет'}",
        f"Нарушения температуры: "
        f"{sorted(tmp_set) or 'нет'}",
        f"Свет И температура: "
        f"{sorted(power_and_temp) or 'нет'}",
        f"Без пороговых нарушений: "
        f"{sorted(good_rooms) or 'нет'}",
        "",
        f"5. СТАТИСТИЧЕСКИЕ ВСПЛЕСКИ "
        f"(правило {K_SIGMA} * sigma)",
    ])

    alerts = find_sigma_outliers(records, K_SIGMA)

    if alerts:
        for alert in alerts:
            lines.append(f"! {alert}")
    else:
        lines.append("Выбросов не обнаружено")

    lines.append("=" * 70)

    return "\n".join(lines)

def self_test() -> None:
    """Автоматические проверки основных алгоритмов."""

    # Проверка медианы
    sample = [5.0, 1.0, 3.0]

    assert median(sample) == 3.0

    # Исходный список не должен изменяться
    assert sample == [5.0, 1.0, 3.0]

    assert median([4.0, 1.0, 3.0, 2.0]) == 2.5

    # Проверка бинарного поиска
    assert binary_search(
        ["12-201", "12-203", "12-205"],
        "12-203"
    ) == 1

    assert binary_search(
        ["12-201", "12-203"],
        "12-999"
    ) == -1

    # Проверка сортировки вставками
    sample_pairs = [
        ("12-201", 4),
        ("12-202", 3),
        ("12-203", 6)
    ]

    assert insertion_sort_desc(sample_pairs) == [
        ("12-203", 6),
        ("12-201", 4),
        ("12-202", 3)
    ]

    print("[OK] Все автоматические проверки пройдены")

def main() -> None:

    self_test()

    records, errors = load_meters("meters.csv")

    violations = find_violations(records)

    sorted_rooms = sorted(KNOWN_ROOMS)

    while True:

        print("\n" + "=" * 55)

        print(f"МЕНЮ ЭНЕРГОАУДИТА ({FLOOR_ID})")

        print("=" * 55)

        print("1 - Итоги импорта CSV")
        print("2 - Поиск аудитории")
        print("3 - Статистические всплески")
        print("4 - Сформировать акт report.txt")
        print("0 - Выход")

        choice = input("\nВаш выбор: ").strip()

        match choice:

            case "1":

                print("\nРЕЗУЛЬТАТ ЗАГРУЗКИ")

                print(f"Принято: {len(records)}")

                print(
                    f"Отклонено: {len(errors)}"
                )

                print(
                    f"Всего нарушений: "
                    f"{len(violations)}"
                )

            case "2":

                code = input(
                    "Введите номер аудитории: "
                ).strip()

                pos = binary_search(
                    sorted_rooms, code
                )

                if pos >= 0:

                    cnt = sum(
                        1
                        for v in violations
                        if v["room_id"] == code
                    )

                    print(
                        f"[Найдена за O(log n)] "
                        f"Аудитория {code}"
                    )

                    print(
                        f"Количество нарушений: {cnt}"
                    )

                else:

                    print(
                        "Аудитория не числится на этаже!"
                    )

            case "3":

                print("\nСТАТИСТИЧЕСКИЕ ВСПЛЕСКИ")

                alerts = find_sigma_outliers(
                    records, K_SIGMA
                )

                if alerts:

                    for alert in alerts:
                        print("!", alert)

                else:

                    print("Выбросов не обнаружено")

            case "4":

                report = build_report(
                    records,
                    len(errors),
                    violations
                )

                Path("report.txt").write_text(
                    report,
                    encoding="utf-8"
                )

                print("\n" + report)

                print(
                    "\n[OK] Акт сохранён в report.txt"
                )

            case "0":

                print("Работа завершена.")

                break

            case _:

                print(
                    "Неизвестная команда, "
                    "введите цифру от 0 до 4."
                )

if __name__ == "__main__":
    main()