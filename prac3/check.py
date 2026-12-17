from service import check

N = 25
K = 8 + N % 5

def report(case, expected, actual):
    status = "PASS" if actual == expected else "FAIL"
    print(case, expected, actual, status, sep=" | ")

#основные тест-кейсы
cases = [
([0, 60], "OK"),
([30] * K, "OK"),
(None, "TYPE"),
([], "EMPTY"),
([30, True], "BAD_ITEM"),
([61], "BAD_ITEM"),
([-1], "BAD_ITEM"),
([None] * (K + 1), "OVERLOAD")
]
print(f"N = {N}, K = {K}")

for i, (values, expected) in enumerate(cases, 1):
    report(f"Б-{i:02}", expected, check(values, K))

#Б-09. стресс-тест: перегрузка и следующий обычный пакет
overload_result = check([30] * (1000 * K), K)
recovery_result = check([30], K)

actual = (overload_result, recovery_result)
report("Б-09", ("OVERLOAD", "OK"), actual)

#Б-10. дополнительная проверка восстановления
overload_result = check([30] * (1000 * K), K)
recovery_result = check([30] * K, K)

actual = (overload_result, recovery_result)
report("Б-10", ("OVERLOAD", "OK"), actual) 