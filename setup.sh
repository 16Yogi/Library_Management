#!/usr/bin/env bash
# Windows setup for Library Management (Git Bash or any bash that can see py, node, and mysql).
# From the project folder:
#   bash setup.sh
# Optional MySQL root password, used only to create the lms database and user:
#   MYSQL_ROOT_PASSWORD=1234 bash setup.sh

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

echo "== Library management setup =="

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  echo "Node.js and npm are required. Install the LTS build from https://nodejs.org and reopen the terminal."
  exit 1
fi

if command -v py >/dev/null 2>&1 && py -3.13 -c "import sys" >/dev/null 2>&1; then
  PY=(py -3.13)
elif command -v python3.13 >/dev/null 2>&1; then
  PY=(python3.13)
else
  echo "Python 3.13 is required. Python 3.14 cannot install the pinned backend packages."
  echo "Install it from https://www.python.org/downloads/release/python-3130/ and enable the py launcher."
  exit 1
fi

echo "Using $("${PY[@]}" -c "import sys; print(sys.executable)")"

if [[ ! -x backend/venv/Scripts/python.exe ]]; then
  echo "Creating backend virtual environment"
  "${PY[@]}" -m venv backend/venv
fi

echo "Installing Python packages"
backend/venv/Scripts/python.exe -m pip install --upgrade pip
backend/venv/Scripts/python.exe -m pip install -r backend/requirements.txt

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Created .env from .env.example. Set DATABASE_URL and MYSQL_PASSWORD before starting the API."
else
  echo ".env already exists"
fi

if [[ ! -f config/settings.json ]]; then
  cp config/settings.example.json config/settings.json
  echo "Created config/settings.json"
else
  echo "config/settings.json already exists"
fi

echo "Installing frontend packages"
(cd frontend && npm install)

if command -v mysql >/dev/null 2>&1 && [[ -n "${MYSQL_ROOT_PASSWORD:-}" ]]; then
  echo "Creating MySQL database and lms user"
  mysql_user="$(grep -E '^MYSQL_USER=' .env | cut -d= -f2-)"
  mysql_password="$(grep -E '^MYSQL_PASSWORD=' .env | cut -d= -f2-)"
  mysql_database="$(grep -E '^MYSQL_DATABASE=' .env | cut -d= -f2-)"
  mysql --protocol=tcp -h 127.0.0.1 -u root -p"${MYSQL_ROOT_PASSWORD}" <<SQL
CREATE DATABASE IF NOT EXISTS \`${mysql_database}\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS '${mysql_user}'@'localhost' IDENTIFIED BY '${mysql_password}';
ALTER USER '${mysql_user}'@'localhost' IDENTIFIED BY '${mysql_password}';
GRANT ALL PRIVILEGES ON \`${mysql_database}\`.* TO '${mysql_user}'@'localhost';
FLUSH PRIVILEGES;
SQL
  echo "Database user is ready. Load tables once with: mysql -u root -p < database/lms.sql"
else
  echo "Skipped MySQL. Start MySQL, then load the schema:"
  echo "  mysql -u root -p < database/lms.sql"
fi

cat <<EOF

Setup finished.

API (from backend, after activating the virtual environment):
  backend\\venv\\Scripts\\activate
  python -m uvicorn app.main:app --reload --port 8000

Frontend:
  cd frontend
  npm run dev

Sign in with the admin email and password in config/settings.json.
EOF
