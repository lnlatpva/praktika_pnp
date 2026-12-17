def check(values, capacity):
    #проверка типа входных данных
    if not isinstance(values, list):
        return "TYPE"
    #проверка на пустой список
    if not values:
        return "EMPTY"
    #проверка вместимости пакета
    if len(values) > capacity:
        return "OVERLOAD"
    #проверка элементов списка
    for x in values:
        if type(x) not in (int, float) or not 0 <= x <= 60:
            return "BAD_ITEM"
    #все проверки пройдены успешно
    return "OK"
