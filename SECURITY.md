# Security / Безопасность

**[English](#english) | [Русский](#русский)**

<a name="english"></a>
## English

### Supported versions

Only the latest commit on `main` gets fixes. There are no releases yet.

### How to report

Report security issues privately, not in a public issue:

- a GitHub security advisory for this repository (the "Report a vulnerability" button on the Security tab), or
- e-mail itsrudywolf@gmail.com, or Telegram t.me/rudy_wolf.

Say what and where (file, version) and how to reproduce. Do not include real tokens, keys, update URLs or personal data in the report, and no screenshots from a real watch: they show calendar entries and health values.

### Scope

In scope:

- the Nocturne Push app: the LAN receiver (UDP discovery and TCP transfer from a PC), the HTTPS update fetch, the size, SHA-256 and signature checks, handling of the validation token;
- the build scripts (`tools/`, `pusher/`, Gradle files, `push.ps1`);
- the CI configuration.

Out of scope: bugs in the Wear OS or Samsung watch face runtime, behaviour of the Watch Face Format itself, and problems that need physical access to an unlocked watch.

### Trust model

- The watch accepts a face only when it is signed with the same key as the face bundled in the installed Nocturne Push app, and has the expected package name. Anyone who installs a build signed by someone else trusts that person's key, for all later updates. If you want to depend on nobody else's key, build from source and sign with your own key (an app signed with another key cannot be updated over this one; uninstall it first).
- The sender on the local network is not authenticated. The SHA-256 and the validation token give integrity, not authenticity. A stranger on the same Wi-Fi can, at worst, interrupt a transfer. Use the PC update only on a network you trust.
- Updates from a server use HTTPS with the system certificate check, then size, SHA-256 and the same signature check.
- Personal builds are signed with the local debug key and are not meant for publication.
- An APK built with a private update URL embeds that URL (and the URL is the only access control of that server). Such an APK must not be published or shared.
- The repository holds no secrets. gitleaks runs in pre-commit and in CI. `local.properties` (update URL, keystore settings) is never committed.

<a name="русский"></a>
## Русский

### Поддерживаемые версии

Исправления выходят только для последнего коммита в `main`. Выпусков пока нет.

### Как сообщить

О проблемах безопасности пишите лично, не в открытый issue:

- через security advisory этого репозитория (кнопка «Report a vulnerability» на вкладке Security) или
- на почту itsrudywolf@gmail.com либо в Telegram t.me/rudy_wolf.

Укажите что и где (файл, версия) и как воспроизвести. Реальные токены, ключи, адреса обновлений и личные данные в сообщение не вкладывайте; снимки с настоящих часов тоже: на них события календаря и показатели здоровья.

### Область

В области: приложение Nocturne Push (приём по локальной сети: UDP-обнаружение и TCP-передача с ПК, загрузка обновления по HTTPS, проверки размера, SHA-256 и подписи, обращение с токеном проверки); скрипты сборки (`tools/`, `pusher/`, файлы Gradle, `push.ps1`); конфигурация CI.

Вне области: ошибки рантайма циферблатов Wear OS и Samsung, поведение самого Watch Face Format, проблемы, которым нужен физический доступ к разблокированным часам.

### Модель доверия

- Часы принимают циферблат, только если он подписан тем же ключом, что и циферблат из комплекта установленного приложения Nocturne Push, и имеет ожидаемое имя пакета. Кто ставит сборку, подписанную кем-то другим, доверяет ключу этого человека и для всех следующих обновлений. Если не хотите зависеть от чужого ключа, соберите из исходников и подпишите своим (приложение с другой подписью нельзя обновить поверх этого, сначала удалите его).
- Отправитель в локальной сети не аутентифицируется. SHA-256 и токен проверки дают целостность, но не подлинность. Посторонний в той же Wi-Fi сети в худшем случае может прервать передачу. Обновляйте с ПК только в доверенной сети.
- Обновление с сервера идёт по HTTPS с системной проверкой сертификата, затем проверяются размер, SHA-256 и та же подпись.
- Личные сборки подписаны локальным отладочным ключом и не предназначены для публикации.
- APK, собранный с приватным адресом обновлений, содержит этот адрес (а адрес — единственная защита того сервера). Такой APK нельзя публиковать и передавать.
- В репозитории нет секретов. gitleaks работает в pre-commit и в CI. `local.properties` (адрес обновлений, настройки хранилища ключей) в git не попадает.
