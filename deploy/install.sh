#!/usr/bin/env bash
# Install or update SantaBot as a systemd service.
#
#   sudo ./deploy/install.sh                      # from the project folder on the server
#   sudo PYTHON=python3.12 ./deploy/install.sh    # use a specific interpreter
#
# Safe to run again: it updates the code and dependencies, keeps /opt/santabot/.env
# and restarts the service.
set -euo pipefail

APP_USER=santabot
APP_DIR=/opt/santabot
SERVICE=santabot
PYTHON="${PYTHON:-python3}"
MIN_PYTHON="3.10"

info() { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!!\033[0m %s\n' "$*" >&2; }
die() { printf '\033[1;31mERROR:\033[0m %s\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "run it with sudo: sudo $0"
command -v systemctl >/dev/null || die "systemd (systemctl) is not available on this system"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
[[ -f "$SRC_DIR/santabot/__main__.py" ]] || die "cannot find the project next to this script ($SRC_DIR)"

# --- 1. Python --------------------------------------------------------------
command -v "$PYTHON" >/dev/null || die "$PYTHON not found. Install it: apt install python3 python3-venv"
"$PYTHON" - "$MIN_PYTHON" <<'EOF' || die "Python $MIN_PYTHON+ is required, found $("$PYTHON" -V 2>&1)"
import sys
need = tuple(map(int, sys.argv[1].split(".")))
sys.exit(sys.version_info[:2] < need)
EOF
info "Using $("$PYTHON" -V 2>&1) ($(command -v "$PYTHON"))"

# --- 2. System user (no shell, no login) -----------------------------------
if ! id "$APP_USER" >/dev/null 2>&1; then
    info "Creating system user $APP_USER"
    useradd --system --no-create-home --home-dir "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"
fi

# --- 3. Code ------------------------------------------------------------------
info "Copying the bot to $APP_DIR"
install -d -o root -g root -m 755 "$APP_DIR"
rm -rf "$APP_DIR/santabot.new"
cp -r "$SRC_DIR/santabot" "$APP_DIR/santabot.new"
# Drop caches and macOS junk (._* AppleDouble files, .DS_Store) if the folder was copied from a Mac.
find "$APP_DIR/santabot.new" \( -name '__pycache__' -o -name '._*' -o -name '.DS_Store' \) -prune -exec rm -rf {} +
rm -rf "$APP_DIR/santabot"
mv "$APP_DIR/santabot.new" "$APP_DIR/santabot"
install -o root -g root -m 644 "$SRC_DIR/requirements.txt" "$APP_DIR/requirements.txt"

# --- 4. Virtualenv and dependencies ------------------------------------------
if [[ -x "$APP_DIR/.venv/bin/python" ]] && \
   [[ "$("$APP_DIR/.venv/bin/python" -V 2>&1)" != "$("$PYTHON" -V 2>&1)" ]]; then
    info "Python version changed, recreating the virtualenv"
    rm -rf "$APP_DIR/.venv"
fi
if [[ ! -x "$APP_DIR/.venv/bin/python" ]]; then
    info "Creating the virtualenv"
    "$PYTHON" -m venv "$APP_DIR/.venv" || {
        rm -rf "$APP_DIR/.venv"
        die "could not create a virtualenv. On Debian/Ubuntu: apt install python3-venv"
    }
fi
info "Installing dependencies"
"$APP_DIR/.venv/bin/pip" install --quiet --disable-pip-version-check --upgrade pip
"$APP_DIR/.venv/bin/pip" install --quiet --disable-pip-version-check -r "$APP_DIR/requirements.txt"
"$APP_DIR/.venv/bin/python" -m compileall -q "$APP_DIR/santabot"

# --- 5. Config ------------------------------------------------------------
NEED_TOKEN=0
if [[ ! -f "$APP_DIR/.env" ]]; then
    if [[ -f "$SRC_DIR/.env" ]]; then
        info "Copying .env from the project folder"
        cp "$SRC_DIR/.env" "$APP_DIR/.env"
    else
        info "Creating $APP_DIR/.env from .env.example"
        cp "$SRC_DIR/.env.example" "$APP_DIR/.env"
    fi
fi
EXAMPLE_TOKEN="$(grep -E '^BOT_TOKEN=' "$SRC_DIR/.env.example" | head -1)"
CURRENT_TOKEN="$(grep -E '^BOT_TOKEN=' "$APP_DIR/.env" | head -1 || true)"
if [[ -z "${CURRENT_TOKEN#BOT_TOKEN=}" || "$CURRENT_TOKEN" == "$EXAMPLE_TOKEN" ]]; then
    NEED_TOKEN=1
fi

# --- 6. Permissions ---------------------------------------------------------
# Everything belongs to root and is read-only for the bot; only the bot (and root)
# can read the token.
chown -R root:root "$APP_DIR/santabot" "$APP_DIR/.venv"
chmod -R u=rwX,go=rX "$APP_DIR/santabot" "$APP_DIR/.venv"
chown root:"$APP_USER" "$APP_DIR/.env"
chmod 640 "$APP_DIR/.env"

info "Checking that user $APP_USER can read the config and load the code"
runuser -u "$APP_USER" -- test -r "$APP_DIR/.env" || die "user $APP_USER cannot read $APP_DIR/.env"
# Run from $APP_DIR exactly like systemd does (WorkingDirectory), not from the project folder.
(cd "$APP_DIR" && runuser -u "$APP_USER" -- "$APP_DIR/.venv/bin/python" -c "import santabot.__main__") \
    || die "the bot cannot be loaded as user $APP_USER (see the error above)"

# --- 7. MongoDB -----------------------------------------------------------------
MONGO_URI="$(grep -E '^MONGO_URI=' "$APP_DIR/.env" | head -1 | cut -d= -f2- || true)"
if [[ -z "$MONGO_URI" || "$MONGO_URI" == *localhost* || "$MONGO_URI" == *127.0.0.1* ]]; then
    if ! systemctl is-active --quiet mongod 2>/dev/null; then
        warn "MongoDB (mongod) is not running on this server. Install and start it first (see README),"
        warn "or point MONGO_URI in $APP_DIR/.env to another server."
    fi
fi

# --- 8. systemd -----------------------------------------------------------------
info "Installing the systemd unit"
install -o root -g root -m 644 "$SRC_DIR/deploy/santabot.service" "/etc/systemd/system/$SERVICE.service"
systemctl daemon-reload
systemctl enable "$SERVICE" >/dev/null 2>&1

if [[ $NEED_TOKEN -eq 1 ]]; then
    warn "BOT_TOKEN is not set yet. Edit the config and start the bot:"
    echo "    sudo nano $APP_DIR/.env"
    echo "    sudo systemctl restart $SERVICE"
    exit 0
fi

info "Restarting $SERVICE"
systemctl restart "$SERVICE"
sleep 3
if systemctl is-active --quiet "$SERVICE"; then
    info "Done! The bot is running. Logs: journalctl -u $SERVICE -f"
else
    warn "The service did not start. Last log lines:"
    journalctl -u "$SERVICE" -n 30 --no-pager || true
    exit 1
fi
