# Курсовая работа: Анализ объявлений Авито с помощью методов Big Data

Тема: **«Анализ объявлений Авито с помощью методов Big Data»**  
Практика: интерактивный дашборд (Plotly) + расчёт метрик (pandas).  
Теория: `output/Kursovaya_Analiz_obyavleniy_Avito_BigData.docx`.

## Состав проекта

```
Курсач/
├── data/
│   └── updated_dataset.csv          # Исходный датасет (Kaggle: Branded Bottoms Resale Dataset)
├── scripts/
│   ├── calc_metrics.py              # Расчёт метрик и проверка гипотез H1–H6
│   ├── build_dashboard.py           # Сборка интерактивного дашборда (HTML)
│   ├── export_charts.py             # Экспорт графиков в PNG (для отчёта)
│   └── build_report_docx.py         # Генерация DOCX-отчёта (теория + результаты)
├── output/
│   ├── dashboard.html               # Интерактивный дашборд (открыть в браузере)
│   ├── enriched.csv                 # Обогащённая витрина данных (после ETL/feature engineering)
│   ├── metrics_summary.json         # Сводка рассчитанных метрик (создаётся скриптом)
│   ├── dashboard_assets/            # PNG-графики для отчёта
│   └── Kursovaya_Analiz_obyavleniy_Avito_BigData.docx  # Готовая курсовая
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── run_all.bat                      # Быстрый запуск пайплайна на Windows
└── README.md
```

## Исходные данные

- Датасет: **Branded Bottoms Resale Dataset** (Kaggle) — `data/updated_dataset.csv`
- Объём: 5440 объявлений, 24 атрибута, 6 брендов, 7 регионов.
- Ключевые поля: `brand`, `condition`, `price`, `user/seller_score/rating_average`, `follower_count`, `location`, `makeoffer`, `price_drops`, `hashtags`, `color`, `category_path_size`, `title`, `image_path`.

## Гипотезы (H1–H6)

- **H1.** Чем полнее оформлено объявление, тем выше цена.
- **H2.** Объявления без цены/«переоценённые» продаются медленнее (прокси: `price_drops`).
- **H3.** Рейтинг и активность продавца дают «премию за доверие» к цене.
- **H4.** Состояние (`condition`) — главный драйвер цены; «как новое» даёт непропорционально высокую премию.
- **H5.** Продавцы с высоким рейтингом и большой аудиторией ставят цены выше, но продают быстрее.
- **H6.** География (`location`) объясняет разброс цен сильнее, чем бренд.

## Метрики

- Медианная цена по брендам и состояниям (`price × brand × condition`)
- Коэффициент вариации цены внутри бренда (CV)
- Доля объявлений со снижением цены (`price_drops != null/есть снижение`) — прокси неликвидности
- Индекс заполненности описания (hashtags, color, category_path_size, title, image)
- Доля объявлений с торгом (`makeoffer = True`)
- Рейтинг-премия (топ-20% по рейтингу vs остальные, нормировка на бренд/состояние)
- Географический индекс цен (медиана региона/бренда к медиане бренда)

## Как запустить (локально, Windows)

1. Установить Python 3.11+.
2. Установить зависимости:
   ```bash
   pip install -r requirements.txt
   ```
3. Запустить пайплайн:
   ```bash
   python scripts/calc_metrics.py
   python scripts/export_charts.py
   python scripts/build_dashboard.py
   ```
   Или одним файлом: `run_all.bat`
4. Открыть дашборд: `output/dashboard.html` (двойной клик в браузере).

> Для пересборки DOCX-отчёта: `python scripts/build_report_docx.py` (требуются PNG-графики в `output/dashboard_assets/`).

## Как запустить (Docker)

```bash
docker compose up --build
```
После выполнения артефакты появятся в `./output/`.

## Примечания

- Поле «срок продажи» в датасете отсутствует, поэтому для H2 используется прокси — факт снижения цены (`price_drops`).
- Дашборд автономный (HTML с встроенным Plotly), сервер не требуется.
- При необходимости можно заменить файловое хранилище на DWH (PostgreSQL/ClickHouse) и оркестрацию на Airflow — структура пайплайна (raw → cleansed → mart → dashboard) сохранится.
