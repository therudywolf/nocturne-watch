# Contributing / Участие в проекте

[English](#english) · [Русский](#русский)

## English

### Licence

The project uses the **PolyForm Noncommercial License 1.0.0** ([LICENSE](LICENSE), [NOTICE](NOTICE)). By contributing you license your work under the same licence and allow the project owner to relicense it later. Submit only artwork you drew yourself. See [NOTICE](NOTICE) for attribution.

### Before opening a pull request

1. Follow [Build and develop](docs/BUILD.md#checks). Use Python 3.12 and the pinned dependencies. For the watch face build, use JDK 17 and Android SDK 37.0.
2. Edit the generators in `tools/` and include the regenerated resources in the same change. Keep English and Russian strings in sync. Match the surrounding language for code comments.
3. Preserve released setting and option IDs, types, preset order and complication slots. Append new choices. Avoid nested WFF configurations, which can crash the Samsung editor.
4. Run all checks in the build guide, including `python -m ruff check tools` and `python tools/measure.py --check`. The battery budget is mandatory. Keep per-frame sources and continuously running animations out of economy mode.
5. For visual changes, attach synthetic before and after renders from `tools/preview.py` at the same scale and the budget summary. List unverified device behaviour in the description and documentation.
6. Review the diff and attachments. Exclude binaries built locally, keys, credentials, personal paths, network addresses, raw logs and real-watch screenshots. For local secret checks, install pre-commit and run `pre-commit install` once. Report security issues through [SECURITY.md](SECURITY.md).

Keep each pull request to one logical change and complete the checklist. Write commit messages in English using [Conventional Commits](https://www.conventionalcommits.org/).

## Русский

### Лицензия

Проект распространяется по **PolyForm Noncommercial License 1.0.0** ([LICENSE](LICENSE), [NOTICE](NOTICE)). Отправляя изменения, вы предоставляете их на условиях той же лицензии и разрешаете владельцу проекта в дальнейшем изменить лицензию. Присылайте только собственные рисунки. Сведения об авторстве приведены в [NOTICE](NOTICE).

### Перед отправкой изменений

1. Откройте [руководство по сборке](docs/BUILD.ru.md#проверки). Используйте Python 3.12 и зафиксированные версии зависимостей. Для сборки циферблата нужны JDK 17 и Android SDK 37.0.
2. Правьте генераторы в `tools/` и включайте обновлённые ресурсы в то же изменение. Синхронно обновляйте английские и русские строки. Для комментариев сохраняйте язык окружающего кода.
3. Сохраняйте идентификаторы и типы выпущенных настроек, идентификаторы вариантов, порядок пресетов и слоты усложнений. Добавляйте варианты в конец списка. Вложенные настройки WFF могут вызвать сбой редактора Samsung.
4. Выполните все проверки из руководства, включая `python -m ruff check tools` и `python tools/measure.py --check`. Соблюдайте бюджет батареи. Исключите покадровые источники и непрерывные анимации в экономном режиме.
5. При изменении внешнего вида приложите два превью из `tools/preview.py` на вымышленных данных в одном масштабе и сводку по бюджету. Отметьте в описании и документации, что осталось непроверенным на часах.
6. Просмотрите изменения и вложения. Исключите собранные пакеты, ключи, данные доступа, личные пути, сетевые адреса, сырые логи и снимки реальных часов. Для локальной проверки секретов установите pre-commit и один раз выполните `pre-commit install`. Об уязвимостях сообщайте по [инструкции](SECURITY.md).

Посвятите каждый pull request одному изменению и заполните список проверок. Пишите сообщения коммитов на английском в формате [Conventional Commits](https://www.conventionalcommits.org/).
