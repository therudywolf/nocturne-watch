# Security / Безопасность

[English](#english) · [Русский](#русский)

## English

Only the latest commit on `main` gets fixes. There are no releases yet.

### Report a vulnerability

Use **Security → Report a vulnerability** in this repository if available. If private reporting is unavailable, keep the details private. Do not post them in an issue, pull request or discussion.

Include the version or commit, affected file, impact and minimal steps to reproduce with synthetic data. Omit keys, credentials, personal paths, network addresses, raw logs and device screenshots. Screenshots may reveal calendar entries and health data.

### Source and build checks

Keep local configuration, signing material and build outputs outside version control. Review changes to build scripts and dependencies before running them. CI checks the source tree and scans commits with Gitleaks. Review attachments and generated files manually as well.

## Русский

Исправления выходят только для последнего коммита в `main`. Выпусков пока нет.

### Как сообщить об уязвимости

Откройте в репозитории **Security → Report a vulnerability**, если эта функция доступна. Если закрытая отправка недоступна, сохраните подробности в тайне. Не публикуйте их в задачах, pull request или обсуждениях.

Укажите версию или коммит, затронутый файл, последствия и минимальные шаги воспроизведения на вымышленных данных. Исключите ключи, данные доступа, личные пути, сетевые адреса, сырые логи и снимки устройства. На снимках могут быть видны события календаря и показатели здоровья.

### Проверка исходников и сборки

Храните локальные настройки, материалы подписи и результаты сборки вне Git. Перед запуском просматривайте изменения сценариев сборки и зависимостей. CI проверяет дерево исходников и ищет секреты в коммитах с помощью Gitleaks. Дополнительно проверяйте вложения и сгенерированные файлы вручную.
