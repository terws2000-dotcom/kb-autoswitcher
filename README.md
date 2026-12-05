# ⌨️ kb-autoswitcher

![Linux](https://img.shields.io/badge/OS-Linux-blue?logo=linux&logoColor=white)
![Hyprland](https://img.shields.io/badge/WM-Hyprland%20%2F%20Wayland-58E1FF)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Zero Dependencies](https://img.shields.io/badge/Dependencies-0-brightgreen)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

**Автоматический фоновый переключатель раскладки EN ↔ RU для Linux (Hyprland / Wayland)** в стиле Punto Switcher / Caramba Switcher — написанный на чистом Python 3 без единой сторонней зависимости.

Начинаешь печатать на русском в английской раскладке (или наоборот) — после первых **3–4 символов** демон понимает, какой язык имелся в виду, сам стирает ошибочный текст, переключает раскладку и перепечатывает набранное в правильном языке.

---

## ✨ Примеры работы

| Что хотел написать | Что начал печатать | Что делает `kb-autoswitcher` |
| --- | --- | --- |
| `привет` | `ghb` (в EN) | На 3-й букве стирает `ghb`, включает **RU** и вводит `при` — дописываешь `вет` |
| `хорошо` | `[jh` (в EN) | На 3-й букве меняет `[jh` → `хор` и переключает на **RU** |
| `hello` | `рудд` (в RU) | На 4-й букве меняет `рудд` → `hell` и переключает на **EN** |
| `sudo` | `ыгв` (в RU) | На 3-й букве меняет `ыгв` → `sud` и переключает на **EN** |
| `не ` / `да ` | `yt ` / `lf ` (в EN) | По пробелу меняет на `не ` / `да ` и переключает на **RU** |
| `git ` / `ls ` | `пше ` / `ды ` (в RU) | По пробелу меняет на `git ` / `ls ` и переключает на **EN** |

### Главные фичи
- ⚡ **Работает на лету** — переключает уже после 3–4 символов, не дожидаясь конца слова.
- 🧠 **Умный детектор** — модель биграмм/триграмм + словари (~22 000 русских и ~58 000 английских слов), задержка обработки < 0.1 мс.
- 🛡️ **Без ложных срабатываний** — не трогает:
  - валидные слова и префиксы (`пшеница`, `руда`, `hello`);
  - сокращения и аббревиатуры (`API`, `SSH`, `ok`, `lol`, `норм`);
  - домены, файлы и код (`main.py`, `google.com`, `don't`, `arr[i]`);
  - пути, флаги и пароли (строки с цифрами, `/`, `-`, `=`);
  - менеджеры паролей (`KeePassXC`, `Bitwarden`, `1Password`, `pinentry`).
- 🔁 **Ручная перекодировка / отмена** — клавиша `Pause` мгновенно перекодирует последнее слово или откатывает автопереключение.
- 🔌 **Поддержка горячего подключения клавиатур** (USB / Bluetooth).
- 📦 **0 сторонних пакетов** — только стандартная библиотека Python 3, Linux `evdev` + `/dev/uinput` и Hyprland IPC.

---

## 🖥️ Требования (Linux)

- **Linux** с **Hyprland (Wayland)** и настроенными раскладками `us,ru` (индексы `0` и `1`, можно поменять в `config.json`).
- **Python 3.10+**.
- Доступ пользователя к `/dev/input/event*` (группа `input`) и `/dev/uinput`.

---

## 🚀 Установка

### Вариант 1: через `git clone`

```bash
git clone https://github.com/terws2000-dotcom/kb-autoswitcher.git
cd kb-autoswitcher
./install.sh
```

### Вариант 2: скачать готовый архив из Releases

1. Скачай `kb-autoswitcher-v1.0.0.tar.gz` со страницы [Releases](https://github.com/terws2000-dotcom/kb-autoswitcher/releases).
2. Распакуй и запусти установщик:

```bash
tar -xzf kb-autoswitcher-v1.0.0.tar.gz
cd kb-autoswitcher
./install.sh
```

### Выдача прав на чтение клавиатуры (один раз)

В Wayland приложения не могут глобально слушать клавиатуру, поэтому демон читает события через Linux `evdev` (`/dev/input/event*`). Добавь пользователя в группу `input`:

```bash
# Навсегда (заработает автоматически после перезахода в сессию)
sudo usermod -aG input $(whoami)
```

Чтобы запустить **сразу без перезахода в систему** (работает в `bash`, `zsh` и `fish`):

```bash
sudo setfacl -m u:$(whoami):r /dev/input/event*
systemctl --user restart kb-autoswitcher.service
```

---

## 🛠️ Управление сервисом

Скрипт `install.sh` устанавливает user-сервис `kb-autoswitcher.service` в автозапуск systemd:

```bash
# Проверить статус
systemctl --user status kb-autoswitcher.service

# Смотреть логи переключений в реальном времени
journalctl --user -u kb-autoswitcher.service -f

# Перезапустить (например, после правки config.json)
systemctl --user restart kb-autoswitcher.service

# Остановить / отключить автозапуск
systemctl --user disable --now kb-autoswitcher.service
```

Тестовый запуск вручную без реального переключения раскладки (`dry-run`):

```bash
python3 daemon.py --dry-run --debug
```

---

## ⚙️ Конфигурация (`config.json`)

| Параметр | По умолчанию | Описание |
| --- | --- | --- |
| `en_layout_index` | `0` | Индекс английской раскладки в Hyprland |
| `ru_layout_index` | `1` | Индекс русской раскладки в Hyprland |
| `min_chars_midword` | `3` | Минимум символов для автопереключения на лету |
| `word_timeout_seconds` | `3.0` | Пауза (сек), после которой буфер слова сбрасывается |
| `key_replay_delay_ms` | `4` | Задержка между синтетическими нажатиями (мс) |
| `layout_switch_settle_ms` | `20` | Пауза после смены раскладки перед перепечаткой (мс) |
| `manual_convert_key` | `"PAUSE"` | Клавиша ручной перекодировки / отмены (`PAUSE`, `SCROLLLOCK`, `INSERT`) |
| `excluded_window_classes` | `[...]` | Классы окон Hyprland, где автопереключение отключено |
| `notify_on_switch` | `false` | Показывать уведомления через `notify-send` |
| `debug` | `false` | Подробное логирование |

---

## 📁 Структура проекта

- `daemon.py` — главный цикл событий (`evdev` + Hyprland IPC + `uinput`).
- `detector.py` — детектор неверной раскладки (n-граммы + словари + эвристики).
- `build_model.py` — генератор языковой модели `lang_model.json` из локальных словарей Linux.
- `hyprland.py` — отслеживание активной раскладки и окна через `.socket2.sock` и `hyprctl`.
- `uinput_kbd.py` — виртуальная клавиатура `/dev/uinput` на чистом Python.
- `evdev_reader.py` — автопоиск физических клавиатур в `/dev/input/event*`.
- `keymap.py` — таблица кодов клавиш Linux `evdev` ↔ US / ЙЦУКЕН.
- `test_detector.py` — набор из 151 автотеста (`python3 test_detector.py`).
- `install.sh` — установщик systemd user-сервиса.

---

## 📄 Лицензия

[MIT](LICENSE) — свободно скачивай, используй и дорабатывай.
