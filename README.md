# StudPortrait

**StudPortrait** - веб-приложение с основным направлением на построение цифрового портрета студента и его анализа

## Installation & launch

### Frontend

**Installation**

```cmd
cd frontend
npm i
```

**Launch**

```cmd
cd frontend
npm run dev
```

---

### Backend

**Installation**

```cmd
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install --ignore-requires-python -r requirements.txt
pip install torch  --index-url https://download.pytorch.org/whl/cu126

```

**Launch**

```cmd
backend/run.sh
```

[Swagger UI и OpenAPI](backend/readme.md#swagger-ui-и-openapi) доступны после входа в StudPortrait по адресам `/portrait/swagger/` и `/portrait/openapi.json`.

**Test**

```cmd
cd backend
.venv\Scripts\activate
cd src
python manage.py test
```

---

### LLM service

**Installation**

```cmd
cd llm
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

**Launch**

```cmd
cd llm
python -m venv .venv
.venv\Scripts\activate
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

---

### Redis

**Installation**

```bash
sudo apt-get update
sudo apt-get install redis-server
```

**Launch**

```bash
sudo service redis-server start
```

**Stop**

```bash
sudo service redis-server stop
```

---

### Database

**Setup**

1. Create PostgresQL database.

2. Excecute SQL code from 'backend\create_database.sql' in your database query tool.

3. Run `python backend/src/manage.py migrate` to create and update application tables.

To import the saved UTMN staff page, run `python backend/src/manage.py import_teachers "path/to/teachers.html"`.

Надо два env -> в frontend/
-> в backend/src

в .env бэка:
DB_NAME=
DB_USER=
DB_PASSWORD=
DB_HOST=
DB_PORT=
REDIS_URL=

в .env фронта
VITE_API_URL=
http://localhost:8000 если локалка, либо пустым, если сервер
