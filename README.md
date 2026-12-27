# ap-nexus

Надбудова Nexus над [ap-rail](https://github.com/ArtPortWeb/ap-rail). Ланцюжок такий: `ap-engine` → `ap-rail` → `ap-nexus`. Рушій і довідники ap-rail підключаються як готові пакети, їхній код сюди не копіюється.

| Пакет | Що робить |
|---|---|
| `packages/ap-nexus-certificates` | Довідник клієнтських сертифікатів УЗ |

## Перший запуск (Windows, PowerShell)

Потрібні [uv](https://docs.astral.sh/uv/) і доступ до приватного реєстру пакетів ArtPort, той самий, що для ap-rail.

```powershell
$env:UV_INDEX_AP_USERNAME = "логін"
$env:UV_INDEX_AP_PASSWORD = "пароль"
uv sync
Copy-Item .env.example .env
uv run manage.py generate_password_key   # рядок з ключем встав у .env
uv run manage.py migrate
uv run manage.py createsuperuser
uv run manage.py runserver
```

Після першого `uv sync` з'явиться `uv.lock`, його треба закомітити.

**Збережи копію `NEXUS_PASSWORD_KEY` окремо від бази.** Без нього паролі сертифікатів не відновити.

## Перенесення з NexusCert

```powershell
uv run manage.py import_nexuscert --dry-run   # лише показати, що буде
uv run manage.py import_nexuscert
```

- Запускай на тому самому комп'ютері й під тим самим користувачем Windows, де працює NexusCert: паролі там зашифровано засобами Windows, і більше ніде вони не розшифруються.
- Базу NexusCert відкрито лише для читання. Інший шлях до неї: `--db шлях\registry.db`.
- Кожен запис стає елементом довідника. Повторний запуск дублів не створює і не змінює назву, код платника й контрагента, вказані вручну.
- Залізничний контрагент підставляється за ЄДРПОУ, якщо знайдено рівно одного. Решту команда перелічить.

## Нові сертифікати

Довідник «Сертифікати» → «Імпорт» → ZIP-архів із `.pfx` і текстовим файлом з паролем. Вручну елемент створити не можна, щоб дати й код завжди збігалися із сертифікатом.

## Безпека

- Файл `.pfx` і закритий ключ не зберігаються.
- Пароль зашифровано ключем із `.env`. Бачать його лише користувачі з правом «Може переглядати паролі сертифікатів» і суперкористувачі.
- `.env`, бази, архіви й сертифікати внесено до `.gitignore`.

## Перевірки

```powershell
uv run pytest
uv run ap-engine-linter
uv run ruff check .
```
