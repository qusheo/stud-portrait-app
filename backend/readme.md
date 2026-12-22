# Логические модули бэкенда

## Запуск сервера

Сервер запускается через uvicorn (дефолт, как в контейнере):

```bash
# из корня репозитория
backend/run.sh            # Git Bash: 3 воркера, порт 8000
backend\run.bat           # cmd
```

Эквивалентная команда вручную:

```bash
cd backend/src
../.venv/Scripts/python.exe -m uvicorn studportrait.asgi:application --host 0.0.0.0 --port 8000 --workers 3
```

Режим разработки (автоперезагрузка при изменении кода, один воркер):

```bash
cd backend/src
../.venv/Scripts/python.exe -m uvicorn studportrait.asgi:application --reload --port 8000
```

Проверка: `curl localhost:8000/portrait/health/` → `{"status": "ok"}`. Остановка — `Ctrl+C`.

## Доступ к API

Без сессии доступны справочники фильтров, каталог проектов, список и карточки преподавателей. Фильтр `get-filter-options-with-counts/` содержит имена и идентификаторы студентов, поэтому для него нужно право `canViewPortrait`.

Студент может читать только свой профиль, результаты, отчёты и рекомендации. Для своей записи в `students/list/` нужно передать `student_id` участника диагностики, связанного с аккаунтом. Общий список, просмотр других студентов и подбор кандидатов доступны администратору, ЦК, АУП и преподавателю.

Защищённые маршруты возвращают HTTP 401 без сессии и HTTP 403 при недостаточных правах. Браузер автоматически отправляет cookie текущей сессии. Для проверки без cookie выполните в PowerShell

```powershell
curl.exe -i http://127.0.0.1:8000/portrait/students/list/  # 401
curl.exe -i http://127.0.0.1:8000/portrait/Filter-options/ # 200
```

Для нового маршрута - правило в [access_control.py](src/portrait/access_control.py). Права ролей заданы в [auth.py](src/portrait/endpoints/auth.py). По умолчанию доступ закрыт.

## Swagger UI и OpenAPI

После входа в StudPortrait откройте документацию на том же хосте. Без действующей сессии сервер возвращает HTTP 401.

| Запуск | Интерфейс | Схема |
| --- | --- | --- |
| Vite или Docker Compose | [Swagger UI](http://localhost:3000/portrait/swagger/) | [OpenAPI JSON](http://localhost:3000/portrait/openapi.json) |
| Бэкенд напрямую | [Swagger UI](http://localhost:8000/portrait/swagger/) | [OpenAPI JSON](http://localhost:8000/portrait/openapi.json) |

В интерфейсе можно фильтровать разделы, посмотреть параметры и форматы ответов, загрузить файл, отправить пример и скачать схему. Для первой проверки подойдут `GET /portrait/health/` или пример анализа свободной темы в разделе «Проекты и подбор». Браузер передаёт cookie сессии, Swagger UI получает свежий CSRF-токен сам. Скрипт и стили поставляются с зависимостями бэкенда.

**Кнопка Execute выполняет запрос к подключённому серверу.** Для проверки импорта, SQL, изменения и удаления данных используйте тестовую базу.

Документация охватывает прикладные маршруты из [portrait/urls.py](src/portrait/urls.py). Админка Django и служебные адреса документации в схему не входят. При добавлении маршрута в `api_patterns` опишите метод, параметры, ответы и ошибки под именем маршрута в соответствующем модуле [endpoints/openapi/](src/portrait/endpoints/openapi/). Проверка из `backend/src` сверяет схему с URLconf и валидирует её по OpenAPI 3.0.

```bash
python -m pytest portrait/tests/openapi
```
