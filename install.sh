#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_DIR="$HOME/.config/systemd/user"
SERVICE_FILE="$SERVICE_DIR/kb-autoswitcher.service"

echo "==> 1. Проверка языковой модели..."
if [[ ! -f "$SCRIPT_DIR/lang_model.json" ]]; then
    python3 "$SCRIPT_DIR/build_model.py"
fi

echo "==> 2. Установка systemd user-сервиса ($SERVICE_FILE)..."
mkdir -p "$SERVICE_DIR"
cat > "$SERVICE_FILE" <<EOF
[Unit]
Description=Automatic EN <-> RU Keyboard Layout Switcher (Hyprland)
After=graphical-session.target
PartOf=graphical-session.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 $SCRIPT_DIR/daemon.py
Restart=on-failure
RestartSec=2
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=graphical-session.target
EOF

systemctl --user daemon-reload
systemctl --user enable kb-autoswitcher.service

echo "==> 3. Проверка прав на /dev/input (группа input)..."
if id -nG "$USER" | grep -qw input; then
    echo "    Пользователь $USER уже в группе input!"
    systemctl --user restart kb-autoswitcher.service
    echo "==> Готово! Сервис запущен."
    systemctl --user status kb-autoswitcher.service --no-pager || true
else
    echo ""
    echo "⚠️  Пользователь $USER пока НЕ состоит в группе 'input' (нужно для чтения клавиатуры в Wayland)."
    echo ""
    echo "Выполните в терминале:"
    echo "  sudo usermod -aG input $USER"
    echo ""
    echo "Чтобы заработало СРАЗУ без перезахода в систему, можно также выполнить:"
    echo "  sudo setfacl -m u:$USER:r /dev/input/event*"
    echo "  systemctl --user restart kb-autoswitcher.service"
    echo ""
    echo "После перезахода в сессию сервис будет запускаться автоматически."
fi
