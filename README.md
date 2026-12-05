# kb-autoswitcher

Автоматический фоновый переключатель раскладки **EN ↔ RU** для **Linux (Hyprland / Wayland)** в стиле Punto Switcher, написанный на чистом Python 3 (без сторонних зависимостей).

## Возможности

- **Переключение на лету (после 3–4 символов):** например, `ghb` → `при`, `рудд` → `hell`, `ыгв` → `sud`, `сщт` → `con` — демон сам стирает ошибочно набранные символы, переключает раскладку в Hyprland и перепечатывает текст в правильной раскладке.
- **Переключение по пробелу для коротких слов (2–3 буквы):** `yt ` → `не `, `lf ` → `да `, `пше ` → `git `, `ды ` → `ls `, `св ` → `cd `.
- **Защита от ложных срабатываний:** не трогает валидные слова/префиксы (`пшеница`, `руда`), сокращения (`ok`, `API`, `SSH`), домены и имена файлов (`main.py`, `google.com`), конструкции с цифрами/слешами/флагами и окна менеджеров паролей (KeePassXC, Bitwarden, 1Password и др.).
- **Ручная перекодировка и отмена:** клавиша `Pause` (настраивается в `config.json`) переводит последнее слово в другую раскладку или отменяет автопереключение.
- **Ноль внешних зависимостей:** использует только стандартную библиотеку Python 3, Linux `evdev` + `/dev/uinput` и Hyprland IPC.

## Установка и запуск

```bash
git clone https://github.com/terws2000-dotcom/kb-autoswitcher.git
cd kb-autoswitcher
./install.sh
```

Для чтения событий клавиатуры в Wayland пользователь должен состоять в группе `input`:

```bash
# Добавить пользователя в группу input (навсегда, заработает после перезахода в сессию)
sudo usermod -aG input $USER

# Чтобы заработало СРАЗУ без перезахода в систему:
sudo setfacl -m u:$(whoami):r /dev/input/event*
systemctl --user restart kb-autoswitcher.service
```

## Управление сервисом

```bash
# Статус
systemctl --user status kb-autoswitcher.service

# Логи в реальном времени
journalctl --user -u kb-autoswitcher.service -f

# Перезапуск после изменения config.json
systemctl --user restart kb-autoswitcher.service

# Тестовый запуск без переключения (dry-run)
python3 daemon.py --dry-run --debug
```

## Настройка (`config.json`)

- `en_layout_index` / `ru_layout_index` — индексы раскладок в Hyprland (по умолчанию `0` = US, `1` = RU).
- `min_chars_midword` — минимальное количество символов для переключения на лету (по умолчанию `3`).
- `manual_convert_key` — клавиша ручной перекодировки/отмены (`PAUSE`, `SCROLLLOCK`, `INSERT`).
- `excluded_window_classes` — классы окон, в которых автопереключение отключено.
- `notify_on_switch` — показывать уведомления через `notify-send` (`true`/`false`).

## Тесты детектора

```bash
python3 test_detector.py
```
