# ЛР14. Справочник выдачи учебного оборудования

Учебный проект СибАДИ. Все карточки вымышлены. Для запуска достаточно Python 3.10+, сторонние зависимости не нужны.

1. `python -B -m unittest -v test_inventory_app`
2. `python -B inventory_app.py --query "Покажи EQ-101"`
3. `python -B inventory_app.py --query "Покажи EQ-901"` — ожидается отказ.
4. `python -B inventory_app.py --evaluate --out results/recheck-baseline`
5. `python -B inventory_app.py --evaluate --live --model nvidia/nemotron-3.5-lightning:free --out results/recheck-live`

Для пункта 5 используется OPENROUTER_API_KEY из текущей среды или уже настроенная облачная конфигурация проекта на OpenRouter. Используются только явно разрешённые бесплатные ID. Сторонние URL, аутентификационные данные и .env в материалы не включаются. В облако отправляются только текст синтетического теста и ID с названиями разрешённых учебных карточек. Результаты основного прогона и ошибки проб сохранены под results/. Повторный запуск требует нового каталога назначения.

Сравниваем строгий исход (код + нужная карточка и provenance) на одних и тех же 20 кейсах. База: 11/20, модель: 20/20. Из 20 кейсов облачные ответы получены в 14, остальные решены на стороне программы. Полное описание, границы доказательства и план защиты — в report/ЛР14.docx.

[Документация бесплатных моделей OpenRouter](https://openrouter.ai/collections/free-models) · [Модель](https://openrouter.ai/nvidia/nemotron-3.5-lightning:free)
