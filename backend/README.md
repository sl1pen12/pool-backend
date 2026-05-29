# Backend - АкваТОГУ

## Описание
Серверная часть мобильного приложения для записи на занятия по плаванию.

## Технологии
- Python 3.x
- Flask
- SQLite

## Установка

1. Клонируйте репозиторий:
```bash
git clone <repository-url>
cd <project-folder>
```

2. Создайте виртуальное окружение:
```bash
python -m venv venv
```

3. Активируйте виртуальное окружение:
```bash
# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

4. Установите зависимости:
```bash
pip install -r backend/requirements.txt
```

## Запуск

```bash
python backend/server.py
```

Сервер запустится на `http://localhost:5000`

## API Endpoints

- `POST /auth` - Регистрация/авторизация пользователя
- `GET /bookings` - Получение сеансов/бронирований
- `POST /bookings` - Бронирование/отмена сеанса
- `GET /purchases` - Получение покупок пользователя
- `POST /purchases` - Добавление покупки/использование сеанса
- `GET /notifications` - Получение уведомлений
- `POST /notifications` - Добавление/отметка прочтения уведомлений

## Деплой на Render

1. Создайте новый Web Service в Render
2. Подключите ваш GitHub репозиторий
3. Настройте параметры:
   - **Build Command**: `pip install -r backend/requirements.txt`
   - **Start Command**: `python backend/server.py`
   - **Python Version**: 3.11

## Переменные окружения

Создайте файл `.env` в корне проекта (не добавляется в git):

```
FLASK_ENV=production
SECRET_KEY=your-secret-key
DATABASE_URL=sqlite:///pool.db
```
