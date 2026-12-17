import csv
from pathlib import Path
from typing import Any

N: int = 25

FLOOR_ID: str = f"12-{1 + N % 8}"

KNOWN_ROOMS: set[str] = {
    f"{FLOOR_ID}0{i}" for i in range(1, 6)
}

Record = dict[str, Any]

# Физические пределы исправных датчиков
PHYSICAL_LIMITS: dict[str, tuple[float, float]] = {
    "power_kwh": (0.0, 200.0),
    "water_l": (0.0, 2000.0),
    "temp_c": (-30.0, 60.0),
}

MISSING_MARKERS: set[str] = {
    "",
    "н/д",
    "поверка",
    "nan",
    "-"
}

class MeterDataError(Exception):
    """Базовое исключение для ошибок счётчиков."""

    reason: str = "Ошибка данных счётчика"

    def __init__(
        self,
        line_no: int,
        field: str,
        raw: str | None
    ) -> None:

        self.line_no = line_no

        super().__init__(
            f"Строка {line_no}: {self.reason} "
            f"в поле '{field}' ({raw!r})"
        )

class UnknownRoomError(MeterDataError):
    reason = "Аудитория отсутствует в паспорте этажа"

class MissingValueError(MeterDataError):
    reason = "Пропущено показание (обрыв связи / поверка)"

class InvalidNumberError(MeterDataError):
    reason = "Нечисловой текст в показании счётчика"

class OutOfRangeError(MeterDataError):
    reason = "Физически невозможное значение (сбой датчика)"

class DuplicateRecordError(MeterDataError):
    reason = "Дубликат показания (аудитория + время)"

def parse_number(
    raw: str | None,
    field: str,
    line_no: int
) -> float:

    text = (raw or "").strip().lower()

    if text in MISSING_MARKERS:
        raise MissingValueError(line_no, field, raw)

    try:
        value = float(text.replace(",", "."))

    except ValueError:
        raise InvalidNumberError(
            line_no, field, raw
        ) from None

    low, high = PHYSICAL_LIMITS[field]

    if not low <= value <= high:
        raise OutOfRangeError(line_no, field, raw)

    return value

def load_meters(
    filename: str = "meters.csv"
) -> tuple[list[Record], list[MeterDataError]]:

    records: list[Record] = []
    errors: list[MeterDataError] = []

    # Множество уникальных показаний
    seen: set[tuple[str, str]] = set()

    with Path(filename).open(
        encoding="utf-8",
        newline=""
    ) as file:

        reader = csv.DictReader(file, delimiter=";")

        for line_no, row in enumerate(reader, start=2):

            try:
                room = (row.get("room_id") or "").strip()

                timestamp = (
                    row.get("timestamp") or ""
                ).strip()

                if room not in KNOWN_ROOMS:
                    raise UnknownRoomError(
                        line_no, "room_id", room
                    )

                if not timestamp:
                    raise MissingValueError(
                        line_no, "timestamp", timestamp
                    )

                record = {
                    "timestamp": timestamp,
                    "room_id": room,
                    "power_kwh": parse_number(
                        row.get("power_kwh"),
                        "power_kwh",
                        line_no
                    ),
                    "water_l": parse_number(
                        row.get("water_l"),
                        "water_l",
                        line_no
                    ),
                    "temp_c": parse_number(
                        row.get("temp_c"),
                        "temp_c",
                        line_no
                    ),
                }

                # Проверка дубликата
                key = (room, timestamp)

                if key in seen:
                    raise DuplicateRecordError(
                        line_no,
                        "room_id + timestamp",
                        f"{room} {timestamp}"
                    )

                seen.add(key)
                records.append(record)

            except MeterDataError as error:
                errors.append(error)

    # Сохранение журнала ошибок
    with Path("errors.log").open(
        "w",
        encoding="utf-8"
    ) as log_file:

        for error in errors:
            log_file.write(f"{error}\n")

    return records, errors

if __name__ == "__main__":

    clean, bad = load_meters("meters.csv")

    print("=" * 60)
    print("РЕЗУЛЬТАТ ЗАГРУЗКИ CSV")
    print("=" * 60)
    print(f"Принято чистых строк: {len(clean)}")
    print(f"Отклонено строк: {len(bad)}")
    print("\nОбнаруженные ошибки:")

    for error in bad:
        print("  x", error)

    print("\n[OK] Журнал сохранён в errors.log")