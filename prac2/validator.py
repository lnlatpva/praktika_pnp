"""Этап 2. Вариант Б. Валидация пакета телеметрии по schema.json."""

import copy
import json
from typing import Any

def load_json_file(filename: str) -> dict[str, Any]:
    """Загружает JSON-файл с диска."""
    with open(filename, "r", encoding="utf-8") as file:
        return json.load(file)

def is_number(value: Any) -> bool:
    """Проверяет числовой тип, исключая bool."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)

def validate_by_schema(
    packet: dict[str, Any],
    schema: dict[str, Any]
) -> tuple[bool, list[str]]:
    """Проверяет пакет по контракту и физическому правилу."""

    errors: list[str] = []
    req_fields = schema["required"]
    props = schema["properties"]

    if not isinstance(packet, dict):
        return False, ["Пакет телеметрии должен быть объектом (object)"]

    # 1. Проверка обязательных полей верхнего уровня
    for field in req_fields:
        if field not in packet:
            errors.append(f"Отсутствует обязательное поле '{field}'")

    if errors:
        return False, errors

    # 2. Проверка строковых идентификаторов
    for field in ("pad_id", "well_id"):
        value = packet[field]

        if not isinstance(value, str) or len(value) < props[field]["minLength"]:
            errors.append(f"Поле '{field}' должно быть непустой строкой")

    # 3. Проверка типов и границ давлений
    for field in ("p_res_mpa", "p_bhp_mpa"):
        rules = props[field]
        value = packet[field]

        if not is_number(value):
            errors.append(f"Поле '{field}' должно быть числом")

        elif not (rules["minimum"] <= value <= rules["maximum"]):
            errors.append(
                f"Давление {field}={value} вне границ схемы "
                f"[{rules['minimum']}; {rules['maximum']}]"
            )

    # 4. Проверка режима работы и признака связи
    allowed_modes = props["mode"]["enum"]

    if packet["mode"] not in allowed_modes:
        errors.append(
            f"Режим mode='{packet['mode']}' "
            f"не входит в enum {allowed_modes}"
        )

    if not isinstance(packet["is_online"], bool):
        errors.append(
            "Поле 'is_online' должно быть логическим типом (boolean)"
        )

    # 5. Проверка перекрёстного физического правила
    p_res = packet["p_res_mpa"]
    p_bhp = packet["p_bhp_mpa"]

    if packet["mode"] == "PUMPING" and is_number(p_res) and is_number(p_bhp):
        if p_bhp > p_res:
            errors.append(
                "Физическое противоречие: "
                "при режиме PUMPING Pзаб > Pпл!"
            )

    # 6. Проверка массива датчиков
    sensors_schema = props["sensors"]
    min_items = sensors_schema["minItems"]
    item_schema = sensors_schema["items"]
    item_props = item_schema["properties"]
    allowed_units = item_props["unit"]["enum"]
    sensors = packet["sensors"]

    if not isinstance(sensors, list) or len(sensors) < min_items:
        errors.append(
            f"Массив 'sensors' должен содержать минимум {min_items} датчика"
        )

    else:
        for idx, item in enumerate(sensors):

            if not isinstance(item, dict):
                errors.append(f"Датчик #{idx} должен быть объектом (dict)")
                continue

            # Проверка обязательных полей датчика
            for field in item_schema["required"]:
                if field not in item:
                    errors.append(
                        f"В датчике #{idx} отсутствует поле '{field}'"
                    )

            # Проверка кода датчика
            if "code" in item:
                code = item["code"]

                if not isinstance(code, str) or len(code) < item_props["code"]["minLength"]:
                    errors.append(
                        f"Датчик #{idx}: поле 'code' должно быть непустой строкой"
                    )

            # Проверка показания датчика
            if "value" in item and not is_number(item["value"]):
                errors.append(
                    f"Датчик #{idx}: поле 'value' должно быть числом"
                )

            # Проверка единицы измерения
            if "unit" in item and item["unit"] not in allowed_units:
                errors.append(
                    f"Датчик #{idx}: единица '{item['unit']}' "
                    f"не входит в enum {allowed_units}"
                )

    return len(errors) == 0, errors


def print_result(
    number: int,
    title: str,
    packet: dict[str, Any],
    schema: dict[str, Any]
) -> None:
    
    """Выводит результат проверки и список ошибок."""

    ok, errors = validate_by_schema(packet, schema)

    status = "УСПЕШНО (VALID)" if ok else "ОТКЛОНЕНО"

    print(f"\n[Сценарий {number}] {title} -> {status}")
    print(f"Количество ошибок: {len(errors)}")

    for error in errors:
        print(f" x {error}")


if __name__ == "__main__":

    schema_doc = load_json_file("schema.json")
    valid_pkt = load_json_file("data.json")

    print("=" * 66)
    print("ЗАПУСК ПРОВЕРКИ КОНТРАКТА ДАННЫХ (Вариант Б)")
    print("=" * 66)

    # Сценарий 1. Проверка эталонного пакета
    print_result(
        1,
        "Эталонный файл data.json",
        valid_pkt,
        schema_doc
    )

    # Сценарий 2. Нарушение enum
    bad_enum = copy.deepcopy(valid_pkt)
    bad_enum["mode"] = "OVERDRIVE"
    bad_enum["sensors"][0]["unit"] = "psi"

    print_result(
        2,
        "Нарушение списков enum",
        bad_enum,
        schema_doc
    )

    # Сценарий 3. Нарушение minItems
    too_few = copy.deepcopy(valid_pkt)
    too_few["sensors"] = too_few["sensors"][:1]

    print_result(
        3,
        "Только 1 датчик в массиве sensors",
        too_few,
        schema_doc
    )

    # Сценарий 4. Физическое противоречие

    bad_phys = copy.deepcopy(valid_pkt)
    bad_phys["mode"] = "PUMPING"
    bad_phys["p_bhp_mpa"] = 50.0
    bad_phys["p_res_mpa"] = 20.0

    print_result(
        4,
        "Противоречие давлений (Pзаб > Pпл)",
        bad_phys,
        schema_doc
    )

    # Сценарий 5. Челлендж №2 — диверсия напарника

    broken_pkt = load_json_file("broken_data.json")

    print_result(
        5,
        "Диверсия напарника",
        broken_pkt,
        schema_doc
    )