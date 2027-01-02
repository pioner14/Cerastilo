# Changelog

Все заметные изменения в Cerastilo. / All notable changes to Cerastilo.

Формат основан на [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/), версии — по [Semantic Versioning](https://semver.org/).
The format is based on [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.3.2] — 2027-01-02

### Исправлено / Fixed

- «👔 Ведёт председатель (участник не нужен)» теперь можно поставить и на планшете: коснитесь ячейки «Участник» и отметьте галочку в окне выбора. Так же — на доске месяца. Раньше пометка была только в меню по правому щелчку.
- “👔 Led by the chairman (no participant needed)” now works on a tablet too: tap the “Participant” cell and tick the box in the selection window, also on the month board. Before, it was only in the right-click menu.

## [0.3.1] — 2027-01-02

### Исправлено / Fixed

- Внеочередной пункт, добавленный в расписание, больше не повторяет номер соседнего раздела: номера в таблице и на бланке идут по порядку (добавленный в «Жизнь» пункт — 8, «Изучение Библии» — 9). На бланке такой пункт теперь стоит на своём месте, а не после Изучения Библии.
- An extra part added to the schedule no longer repeats another part's number: numbers in the table and on the sheet run in order (a part added to “Living” becomes 8, the Congregation Bible Study 9). On the sheet it now stays in its place instead of after the Bible Study.

### Добавлено / Added

- «👔 Ведёт председатель (участник не нужен)» в меню строки пункта (правый щелчок). Например, когда вместо «Местных потребностей» смотрят обращение Руководящего совета. В ячейке и на бланке — имя председателя; «Сегодня», доска месяца и «Назначено N из M» не считают пункт пустым, «Авто» его не заполняет.
- “👔 Led by the chairman (no participant needed)” in a part's row menu (right-click), for example when a Governing Body update replaces “Local Needs”. The chairman's name appears in the cell and on the sheet; “Today”, the month board and “Assigned N of M” no longer count the part as empty, and auto-assign leaves it alone.

### Важно / Important

- Пометку «Ведёт председатель» видит только версия 0.3.1: на ПК и планшете стоит обновить обе программы.
- Only version 0.3.1 understands the “Led by the chairman” mark: update both the PC and the tablet.

## [0.3.0] — 2026-12-27

### Добавлено / Added

- Второй учебный зал (дополнительный класс). Включается в «Настройках» → «Настройки собрания» галочкой «Второй учебный зал»; пока галочка выключена, программа работает как раньше. Во второй зал переносятся только учебные задания: чтение Библии и учебные пункты «Оттачиваем навыки служения». Обсуждения и речи остаются в главном зале.
- Second study room (auxiliary class). Turn it on in Settings → Congregation settings with the “Second study room” checkbox; while it is off, nothing changes. Only student assignments go to the second classroom: the Bible reading and the student items of “Apply Yourself to the Field Ministry”. Discussions and talks stay in the main hall.
- В карточке возвещателя — поле «Зал»: главный, второй или оба (по умолчанию главный). «Авто» учитывает его и не ставит одного человека в оба зала в одну неделю. Неделю можно отдельно включить или выключить кнопкой «🏫 Зал 2». В «Настройках» можно выбрать советника второго зала.
- The publisher card has a “Room” field: main, second or both (main by default). Auto-assign respects it and never puts one person in both halls in the same week. A single week can be switched on or off with the “🏫 Room 2” button. A second-room counselor can be chosen in Settings.
- Второй зал на бланке (PDF, печать, Word «две недели на лист») — колонкой «Доп. класс», на S-89 — с галочкой «В дополнительном классе 1», в письмах и календаре — с пометкой «дополнительный класс». В справке новый раздел 11.1.1.
- The second classroom appears on the schedule sheet (PDF, printing, Word “two weeks per page”) as an “Aux. class” column, on S-89 with the “Auxiliary classroom 1” box ticked, and in emails and calendar files marked “auxiliary classroom”. New help section 11.1.1 “Second study hall”.

### Важно / Important

- Синхронизация: пока второй зал включён, ПК и планшет должны быть версии 0.3.0 — старая версия синхронизироваться откажется.
- Sync: while the second study room is on, both the PC and the tablet must run 0.3.0 — an older version refuses to sync.

## [0.2.2] — 2026-12-26

### Улучшено / Improved

- «Проверить ответы» понимает больше ответов без кнопки: слова согласия и отказа ищутся в первых строках письма, а не только в первом слове («Да, конечно, постараюсь», «Здравствуйте! Буду», «К сожалению, не смогу», «Sure, I’ll be there»). Цитата старого письма и подпись не учитываются, письма только в HTML тоже читаются. «Непонятно» — только если в ответе нет ни согласия, ни отказа или есть и то и другое.
- “Check replies” understands more plain replies: agree and decline words are found anywhere in the first lines, not only as the first word (“Sure, I’ll be there”, “Sorry, I can’t make it”). Quoted text and signatures are ignored, HTML-only replies are read too. A reply is “unclear” only when it has neither or both.
- В письме с заданием над кнопками теперь сказано, что нажать: «нажмите зелёную кнопку „Подтверждаю“ или красную „Не смогу“».
- The assignment email now says which button to press: “click the green ‘I confirm’ button or the red ‘I can't make it’ button”.
- «Проверить ответы» больше не считает «непонятными» копии уведомлений, отправленных самому себе, и письма вроде «Спасибо!», если тот же человек уже нажал кнопку.
- “Check replies” no longer counts copies of notifications sent to yourself, or a “Thanks!” email from someone who already pressed a button, as unclear.
- Если напарник другого пола, при замене и обмене местами появляется предупреждение, а на «Сегодня» — список таких пар.
- A warning appears when replacing or swapping creates a mixed-gender pair, and “Today” lists such pairs.

### Исправлено / Fixed

- Тёмная тема: стрелки ▲▼ у минут пунктов и стрелки выпадающих списков видны (раньше сливались с фоном или были квадратиками), у включённой галочки есть отметка, подписи без лишних рамок, оглавление «Настроек» не обрезается. Светлая тема тоже стала аккуратнее.
- Dark theme: the ▲▼ arrows next to item minutes and the drop-down arrows are visible (they used to blend into the background or show as squares), checked boxes show a tick, labels have no stray frames, and the Settings contents list is no longer cut off. The light theme is tidier too.

## [0.2.1] — 2026-11-24

### Добавлено / Added

- Windows: установщик `Cerastilo-0.2.1-Setup.exe` — ставит программу в Program Files, добавляет её в меню «Пуск», удаляется через «Параметры» → «Приложения». ZIP остаётся как портативная версия без установки. Данные обеих версий — в `%LOCALAPPDATA%\Cerastilo`, при удалении программы они сохраняются.
- Windows: the `Cerastilo-0.2.1-Setup.exe` installer installs the app to Program Files, adds it to the Start menu and can be removed in Settings → Apps. The ZIP stays as the portable version that needs no installation. Both store data in `%LOCALAPPDATA%\Cerastilo`, which is kept when the app is uninstalled.
- README, INSTALL и справка: как запустить программу, если Windows пишет «Система Windows защитила ваш компьютер» («Подробнее» → «Выполнить в любом случае»).
- README, INSTALL and help: how to start the app when Windows shows “Windows protected your PC” (“More info” → “Run anyway”).

### Исправлено / Fixed

- Windows: служебный журнал «Авто» теперь пишется в папку данных, а не в папку программы (из Program Files писать нельзя).
- Windows: the auto-assign log is now written to the data folder instead of the program folder (Program Files is not writable).

## [0.2.0] — 2026-11-24

### Изменено / Changed

- Одна кнопка «📤 Экспорт» на панели «📅 Расписание» вместо «📕 PDF», «📝 TXT» и «⋯ Ещё»: в её меню PDF, Word, TXT и советы S-89 (на узком экране — и «Печать»).
- One “📤 Export” button on the “📅 Schedule” toolbar instead of “📕 PDF”, “📝 TXT” and “⋯ More”: its menu has PDF, Word, TXT and S-89 slips (and “Print” on narrow screens).
- «🕒 История» и «📊 Статистика» объединены в одну вкладку «📊 История и статистика» с двумя страницами; F1 и «❓ Справка» открывают главу той страницы, что сейчас открыта.
- “🕒 History” and “📊 Statistics” are merged into one “📊 History and statistics” tab with two pages; F1 and “❓ Help” open the chapter for the page currently shown.
- Доска месяца стала проще: убраны строка сводки («Назначено…, пустых…») и легенда цветов над доской.
- The month board is simpler: the summary line (“Assigned…, empty…”) and the colour legend above it are gone.
- На планшете списки и таблицы больше не «пружинят» у краёв при прокрутке пальцем.
- On the tablet, lists and tables no longer bounce at the edges when scrolled with a finger.

### Исправлено / Fixed

- Android: проверка обновлений и отправка писем (SMTP/IMAP) не работали — не находились системные сертификаты. Теперь используются сертификаты Android.
- Android: the update check and email (SMTP/IMAP) did not work because system certificates were not found. Android's own certificates are now used.

## [0.1.1] — 2026-11-24

### Добавлено / Added

- Проверка обновлений: в «⚙️ Настройки» → «⬆️ Обновления» видна версия программы, есть кнопка «Проверить обновления» и галочка автопроверки при запуске (не чаще раза в день). Программа только сообщает о новой версии и даёт ссылку, сама ничего не устанавливает. В пакете AUR автопроверка по умолчанию выключена.
- Update check: “⚙️ Settings” → “⬆️ Updates” shows the app version, a “Check for updates” button, and an option to check automatically at startup (at most once a day). The app only tells you about a new version and links to it; it does not install anything. In the AUR package the automatic check is off by default.
- Синхронизация ПК ↔ планшет по Wi-Fi теперь зашифрована: TLS 1.3, ключ получается из кода подключения, сам код по сети не передаётся; код теперь 12 символов (ABCD-EFGH-JKMN), запоминается на обоих устройствах, на планшете есть кнопка «Новый код». Старые и новые версии не синхронизируются друг с другом — обновите оба устройства.
- PC ↔ tablet Wi-Fi sync is now encrypted: TLS 1.3 with a key derived from the connection code, which is never sent over the network; the code is now 12 characters (ABCD-EFGH-JKMN), remembered on both devices, and the tablet has a “New code” button. Old and new versions will not sync with each other — update both devices.

### Изменено / Changed

- Справка переписана: проще и короче, исправлены устаревшие места (планшет стартует без базы, пароль почты не входит в резервную копию, PDF и TXT на узком экране — в меню «⋯ Ещё»). Та же справка теперь на сайте: https://cerastilo.com/docs/
- The built-in help has been rewritten to be simpler and shorter, and outdated passages are fixed (the tablet starts without a database, the email password is not included in backups, PDF and TXT are under "⋯ More" on narrow screens). The same help is now on the website: https://cerastilo.com/docs/en/
- Новый README (RU/EN: установка из готовых сборок, архитектура для разработчиков).
- New README (RU/EN: installation from ready builds, architecture for developers).
- Сборка для Windows теперь на Python 3.14 (нужен для шифрованной синхронизации).
- The Windows build now uses Python 3.14 (required for encrypted sync).

### Исправлено / Fixed

- Пакет AUR: зависимость hicolor-icon-theme, контрольная сумма архива.
- AUR package: hicolor-icon-theme dependency, archive checksum.
- Синхронизация: сканеры сети и случайные подключения больше не блокируют её — в лимит 5 неверных кодов идут только подключения Cerastilo.
- Sync: network scanners and stray connections no longer lock it — only Cerastilo connections count towards the limit of 5 wrong codes.

## [0.1.0] — 2026-11-19

### Русский

Первый публичный релиз Cerastilo — планировщика встреч «Жизнь и служение» для ПК и Android-планшетов.

#### Добавлено
- База возвещателей, квалификации, отпуска.
- Импорт тетради (EPUB, русский и английский).
- Авто-распределение недели и месяца, доска месяца, ручные правки с откатом.
- Письма участникам, .ics, разбор ответов по IMAP.
- Экспорт PDF/TXT/DOCX, бланк S-89, печать.
- Синхронизация ПК ↔ планшет по Wi-Fi.
- Интерфейс и справка на русском и английском.

#### Скачать
- **Arch Linux:** `yay -S cerastilo` (AUR).
- **Linux:** `Cerastilo-0.1.0-x86_64.AppImage`.
- **Windows:** `Cerastilo-0.1.0-windows-x64.zip` — распакуйте и запускайте `cerastilo.exe`, папку рядом не трогайте и не удаляйте.
- **Android (планшеты arm64):** `Cerastilo-0.1.0-arm64-v8a.apk` — первая версия для Android.

#### Важно
- Синхронизация ПК ↔ планшет идёт без шифрования — только в доверенной домашней сети.
- Данные: Linux — `~/.local/share/cerastilo`, Windows — `%LOCALAPPDATA%\Cerastilo`.
- Лицензия: source-available, см. `LICENSE`.

### English

First public release of Cerastilo, a "Life and Ministry" meeting scheduler for PC and Android tablets.

#### Added
- Publishers database, qualifications, absences.
- Workbook import (EPUB, Russian and English).
- Automatic assignment for a week or a month, month board, manual edits with undo.
- Emails to participants, .ics files, reading replies over IMAP.
- Export to PDF/TXT/DOCX, S-89 slips, printing.
- PC ↔ tablet sync over Wi-Fi.
- Interface and help in Russian and English.

#### Downloads
- **Arch Linux:** `yay -S cerastilo` (AUR).
- **Linux:** `Cerastilo-0.1.0-x86_64.AppImage`.
- **Windows:** `Cerastilo-0.1.0-windows-x64.zip` — unzip and run `cerastilo.exe`; keep the folder next to it intact.
- **Android (arm64 tablets):** `Cerastilo-0.1.0-arm64-v8a.apk` — first Android version.

#### Notes
- PC ↔ tablet sync is unencrypted: use it only on a trusted home network.
- Data: Linux — `~/.local/share/cerastilo`, Windows — `%LOCALAPPDATA%\Cerastilo`.
- License: source-available, see `LICENSE`.

[Unreleased]: https://github.com/pioner14/Cerastilo/compare/v0.3.2...HEAD
[0.3.2]: https://github.com/pioner14/Cerastilo/compare/v0.3.1...v0.3.2
[0.3.1]: https://github.com/pioner14/Cerastilo/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/pioner14/Cerastilo/compare/v0.2.2...v0.3.0
[0.2.2]: https://github.com/pioner14/Cerastilo/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/pioner14/Cerastilo/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/pioner14/Cerastilo/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/pioner14/Cerastilo/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/pioner14/Cerastilo/releases/tag/v0.1.0
