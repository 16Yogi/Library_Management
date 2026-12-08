# Library Management System

Circulation desk for catalog, loans, reservations, fines, and members. The API is FastAPI on port 8000. The UI is React and Vite on port 5173. Data is stored in MySQL.

## Requirements

- Python 3.13 and the `py` launcher. Python 3.14 cannot install the pinned packages in `backend/requirements.txt`.
- Node.js LTS and npm
- MySQL 8 running on `127.0.0.1:3306`
- Git Bash, if you use `setup.sh`

## Quick setup (Windows, Git Bash)

From the project folder:

```bash
bash setup.sh
```

To also create the `lms` database user from the values in `.env`:

```bash
MYSQL_ROOT_PASSWORD=your-root-password bash setup.sh
```

The script creates `backend/venv`, installs Python and npm packages, and copies `.env.example` and `config/settings.example.json` when those files are missing. It does not overwrite an existing `.env` or `config/settings.json`.

## Manual setup

```powershell
py -3.13 -m venv backend\venv
backend\venv\Scripts\python.exe -m pip install --upgrade pip
backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
copy .env.example .env
copy config\settings.example.json config\settings.json
cd frontend
npm install
```

Set the same MySQL user, password, host, and database name in both files:

- `.env` → `DATABASE_URL`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`
- `config/settings.json` → `databases.lms`

The API reads `config/settings.json` for the connection it actually uses.

Create the database and user in MySQL, then load the schema once:

```sql
CREATE DATABASE IF NOT EXISTS lms CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'lms'@'localhost' IDENTIFIED BY 'your-password';
GRANT ALL PRIVILEGES ON lms.* TO 'lms'@'localhost';
FLUSH PRIVILEGES;
```

```powershell
mysql -u root -p lms < database\lms.sql
```

`database/lms.sql` drops and recreates the library tables. Run it only on an empty database.

## Run

API, from `backend` with the virtual environment active:

```powershell
.\venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --port 8000
```

UI, from `frontend`:

```powershell
npm run dev
```

Open http://localhost:5173. The first API startup creates the admin account from `config/settings.json` (`admin.email` and `admin.password`). The example values are `admin@library.local` and `ChangeMe123!`.

## Checks

- API health: http://127.0.0.1:8000/health
- Backend tests, from `backend` with the virtual environment active: `python -m pytest`
