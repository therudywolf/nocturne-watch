# Сборка и разработка

[English](BUILD.md) · **Русский**

NOCTURNE // CYBER 3.0.0 рассчитан на круглый экран Galaxy Watch8 Classic 438 × 438, Wear OS 7 / One UI 9 Watch (API 37) и Watch Face Format 5. В репозитории лежат исходники и ресурсы одного модуля `:watchface`. Отображение, касания и автономность этой версии на часах пока не проверены.

## Сборка циферблата

Понадобятся JDK 17, Android SDK Platform 37.0 и Build Tools 36.0.0. Укажите каталог SDK в `ANDROID_HOME`. Запустите Gradle из корня репозитория. При первом запуске обёртка загрузит Gradle и зависимости.

| Платформа | Команда |
|---|---|
| Windows (PowerShell) | `.\gradlew.bat --no-daemon :watchface:assembleRelease` |
| Linux / macOS | `./gradlew --no-daemon :watchface:assembleRelease` |

XML, изображения и шрифты уже лежат в репозитории. Для сборки из чистой копии Python не нужен. Результат появится в `watchface/build/outputs/apk/release/`. Оставляйте пакеты, ключи подписи и локальные настройки вне Git.

## Проверки

Используйте Python 3.12 в виртуальном окружении. Запускайте команды из корня репозитория. Если интерпретатор называется `python3`, подставьте его вместо `python`.

```powershell
python -m pip install -r requirements.txt
python -m compileall -q tools
python -m ruff check tools
python -X utf8 tools/gen_watchface.py --check
python -X utf8 tools/check_refs.py
python -X utf8 -B tools/test_companion_v3.py
python -X utf8 -B tools/cyber_check.py
python -X utf8 tools/measure.py --check
python -X utf8 tools/prepublish.py --check
```

- `gen_watchface.py --check` побайтно сверяет сцену и оба файла строк с результатом генерации без перезаписи. `check_refs.py` проверяет ресурсы, вложенность, переводы и совместимость с `tools/released.json`.
- В версии 3.0.0 есть 8 слотов для усложнений, 19 настроек, 24 темы и 20 пресетов. В строке `refs:` также указано число ресурсов (153 изображения, 5 шрифтов и 138 строк).
- `test_companion_v3.py` проверяет границы изображения и реакции волка в автоматической позе. `cyber_check.py` проверяет сцену, зоны касания, пресеты, работу без данных о погоде и режимы питания.
- `measure.py --check` проверяет [бюджет батареи и памяти](BATTERY.ru.md), в том числе переход из живого режима в «Эконом». Скрипт оценивает нагрузку на экран. Автономность нужно измерять на часах.
- `prepublish.py --check` проверяет наличие обязательных файлов, локальные пути, частные адреса, метаданные изображений и запрещённые файлы. Отдельно просмотрите изменения и вложения на предмет личных данных.

## Генерация ресурсов

Правьте генератор и включайте в изменение его результат. Для правок вёрстки или текста начните с `gen_watchface.py`. Предварительно запускайте `make_assets.py`, только если меняли графику, наборы символов в шрифтах или `tools/assets.json`. Для воспроизводимости растра и шрифтов используйте версии из `requirements.txt`.

```powershell
python -X utf8 tools/make_assets.py
python -X utf8 tools/gen_watchface.py
python -X utf8 tools/preview.py --flavor-icons
python -X utf8 tools/preview.py -o watchface/src/main/res/drawable/preview.png
```

Последние две команды обновляют значки пресетов и изображение для выбора циферблата. После генерации повторите проверки. `tools/fsio.py` сохраняет файлы без изменений, если их содержимое совпадает.

## Превью без часов

```powershell
python -X utf8 tools/preview.py                                   # настройки по умолчанию -> tools/out/preview.png
python -X utf8 tools/preview.py --ambient --set aod=dim -o tools/out/aod.png
python -X utf8 tools/preview.py --theme ice --eyes neon --set secs=chase --set digits=roller
python -X utf8 tools/preview.py --state low --weather 6 --night   # заряд 12 %, дождь, ночь
python -X utf8 tools/preview.py --taps --lang ru                   # зоны касания, системные данные по-русски
python -X utf8 tools/preview.py --src DAY=13 --src WEATHER.HOURS.2.CONDITION=7 --no-event
```

Параметры:

| Параметр | Что делает |
|---|---|
| `--ambient` | всегда включённый экран |
| `--theme`, `--eyes`, `--bg` | то же, что `--set theme=...` и так далее |
| `--set id=значение` | любая настройка, можно повторять (`secs=pulse`, `digits=roller`, `live=TRUE`) |
| `--state` | `default`, `charging`, `low` или `goal` |
| `--weather N` | `WEATHER.CONDITION`: 6 дождь, 7 снег, 9 гроза, 3 туман, 1 ясно |
| `--night` | ночь (звёзды при ясной погоде) |
| `--src ИМЯ=значение` | подставить любой источник данных: дату, время, прогноз |
| `--taps` | нарисовать зоны касания |
| `--no-event` | пустой календарь: на дуге виден прогноз |
| `--lang en\|ru` | язык выдуманных системных данных |
| `--flavor-icons` | нарисовать иконки пресетов в `drawable` |
| `-o` | выходной файл (по умолчанию `tools/out/preview.png`) |

Для превью используются вымышленные данные. Текст по дуге передаётся приблизительно, а из анимации виден один кадр. Сравнивайте версии при одинаковых настройках, данных и масштабе.

## Как устроен циферблат

`tools/gen_watchface.py` строит дерево WFF с помощью `tools/wffxml.py`. В `scene()` поверх фона и погоды рисуются волк, секунды, дата и время. Дальше идут зона будильника, приборы, полоса погоды и усложнения. Сверху накладываются ночная вуаль и маски всегда включённого экрана (AOD). Автоматическую позу в `wolf_block()` определяет `tools/companion_v3.py`.

### Экономный и живой режим

По умолчанию живые эффекты выключены. При включённых эффектах `motion(make)` выбирает анимацию, если заряд выше 30 % или часы заряжаются. При заряде 15 % и ниже без зарядки `LOWBAT` убирает часть декора. В экономном режиме исключите покадровые источники и непрерывные анимации.

«Эконом» и все семь оформлений CYBER задают `live=FALSE`. «Эконом» также отключает секунды и реакции. Для проверки включите живые эффекты и плавный ход секунд, затем выберите «Эконом» и проверьте обычный экран и AOD.

Семь оформлений занимают существующие позиции в списке из 20 пресетов. Все семь выбирают короткий формат даты. У CYBER Classic сохранён идентификатор `nocturne`. Идентификатор `classic` по-прежнему выбирает «Оригинал 2.0».

| Оформление CYBER | ID пресета | AOD |
|---|---|---|
| Classic | `nocturne` | `scan` |
| Ultra | `north` | `scan` |
| Terminal | `matrix` | `scan` |
| Shadow | `dusk` | `scan` |
| Midnight | `den` | `dim` |
| Sport | `trail` | `scan` |
| Essential | `silence` | `eco` |

### Настройки и переводы

- `user_configurations()` задаёт списки, переключатели и цвета. 19 настроек и `Flavors` занимают все 20 записей. Список пресетов тоже заполнен. Расширяйте варианты существующих настроек. Сохраняйте выпущенные идентификаторы, типы, порядок вариантов и пресетов, а также слоты.
- В сцене используйте `list_cfg` или `bool_cfg`. Вложение настройки в вариант другой настройки может привести к сбою редактора Samsung. Для второго условия используйте логическое выражение. `check_refs.py` отклоняет непроверенные сравнения списков.
- В `STRINGS_EN` и `STRINGS_RU` должны совпадать ключи. Используйте `<id>_label`, `<id>_<вариант>` и `flavor_<id>`. Генератор записывает `values/strings.xml` и `values-ru/strings.xml`.
- Для новой темы добавьте в конец `THEMES` идентификатор и пять цветов (акцент, данные, текст, приглушённый цвет, панель), затем обе строки `theme_<id>`. Сравните обычный режим и AOD. Даже для самой затратной темы AOD пределы составляют 3 % тока полностью белого экрана и 15 % светящихся пикселей.

## CI и проверка по схеме

[check.yml](../.github/workflows/check.yml) запускается при изменениях в `main`, в pull request и вручную. Задание `secrets` проверяет коммиты события через Gitleaks. При ручном запуске или недоступности предыдущего коммита оно проверяет всю историю. Задание `check` проверяет исходники и сверяет XML со схемой WFF 5 от Google через Xerces (XSD 1.1). В workflow зафиксирована ревизия схемы и проверяется SHA-256 файла JAR. Задание `apk` выполняется только при ручном запуске. Пакет остаётся на машине сборки.

Для локальной проверки используйте тот же JAR и дерево схемы, что в CI. В `WFF_VALIDATOR` укажите путь к JAR, в `WFF_SCHEMA` - путь к `documents/5/watchface.xsd`. Команда для PowerShell

```powershell
java -cp "$env:WFF_VALIDATOR" tools/ValidateWff.java "$env:WFF_SCHEMA" watchface/src/main/res/raw/watchface.xml
```

См. [правила участия](../CONTRIBUTING.md) и [безопасность](../SECURITY.md). Текст лицензии SIL Open Font License приложен к шрифтам [Tektur](../tools/fonts/Tektur-OFL.txt), [Rajdhani](../tools/fonts/rajdhani/OFL.txt) и [Share Tech Mono](../tools/fonts/sharetechmono/OFL.txt).
