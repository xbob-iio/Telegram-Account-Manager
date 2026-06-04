# Telegram Account Manager

Современное Windows-приложение на Python 3.12 + PyQt6 для управления Telethon-сессиями, API-ключами, прокси, мониторингом и логами.

## Возможности

- Импорт `.session` файлов Telethon и папок с аккаунтами.
- SQLite-хранилище для аккаунтов, API, прокси, настроек, статистики и логов.
- Проверка валидности сессий через Telethon в отдельном asyncio runtime.
- Импорт прокси из TXT/CSV, парсинг форматов `ip:port`, `ip:port:user:pass`, `user:pass@ip:port`.
- Автораспределение API и прокси по аккаунтам.
- Dashboard, Accounts, Proxies, API Manager, Settings и Logs.
- Светлая/темная темы, glassmorphism-стили, плавное появление окна и уведомления.
- Экспорт логов и конфигурации.

> В приложении есть безопасный планировщик мониторинга и настроек активности. Массовые пользовательские действия вроде рассылок или обхода ограничений Telegram намеренно не реализованы.

## Запуск

```powershell
python -m pip install -r requirements.txt
python main.py
```

Данные приложения хранятся в `%LOCALAPPDATA%\TelegramAccountManager`:

- `manager.sqlite3` - база данных.
- `sessions\` - импортированные Telethon-сессии.
- `exports\` - экспорт логов и конфигурации.

## Сборка EXE

```powershell
.\scripts\build_windows.ps1
```

Готовый файл появится в `dist\TelegramAccountManager.exe`.

## Проверки

```powershell
python -m compileall src tests
python -m unittest discover -s tests
```
