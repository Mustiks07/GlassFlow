# Граница распознавания credential prefix в native binary

Расширенный scanner обнаружил в установленной из lock-файла SciPy `_highspy/_core.pyd`
совпадение нового GitHub-token regex. Разбор контекста без вывода значения показал
C++ mangled symbol `highs_callback…__cxx11…`: `ghs_` находилось внутри слова `highs_`,
а не в отдельном credential. Это воспроизводимый ложноположительный результат.

Добавлена лексическая левая граница для GitHub account-token prefixes. Библиотека
или её hash не внесены в allowlist, остальные файлы/паттерны не исключены. Регрессия
отдельно проверяет такой native symbol и настоящий standalone synthetic `ghs_`
токен после `Authorization: Bearer`: первый разрешён, второй по-прежнему отклоняется
без вывода значения. Девять scanner/release guard проверок прошли. Сканируется вся
конкретная поставка, а не только исходники. Runtime приложения от этой правки не меняется.
