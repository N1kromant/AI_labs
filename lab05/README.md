# ЛР5. Локальная большая языковая модель

СибАДИ, «Искусственный интеллект и защита информации». Студент, [группа].

## Что выполнено
Qwen3.5-4B Q4_K_M и Qwen3.5-9B Q4_K_M в LM Studio на ROG. Пять разных запросов, пять повторов с выделением первого, замеры CPU/RAM/GPU/VRAM, 3 температуры × 3 повторения, локальный анализ двух синтетических auth-журналов. Существовавшие измерения 4B сохранены без переписывания; новые измерения датированы отдельно в `results/run_manifest.json`.

## Запуск (PowerShell из lab05)
```powershell
python -m pip install -r requirements.txt
& "$HOME/.lmstudio/bin/lms.exe" server start
& "$HOME/.lmstudio/bin/lms.exe" load qwen3.5-4b --gpu max --parallel 1 --context-length 8192 -y
python src/run_lab.py info
python src/run_lab.py prompts qwen3.5-4b
python src/run_lab.py bench qwen3.5-4b
python src/run_lab.py temperature qwen3.5-4b
python src/log_analyzer.py data/sample_auth.log
python src/log_analyzer.py data/quiet_auth.log
& "$HOME/.lmstudio/bin/lms.exe" unload qwen3.5-4b
& "$HOME/.lmstudio/bin/lms.exe" load qwen3.5-9b --gpu max --parallel 1 --context-length 4096 --identifier lab05-qwen9b -y
python src/run_lab.py prompts lab05-qwen9b
python -m unittest discover -s tests -v
python src/build_report.py
```
Запускайте только одну локальную модель/измерение одновременно. В этой версии LM Studio фактический контекст может отличаться от аргумента CLI (автоподбор памяти); проверяйте `lms ps`. Взвешенное сравнение результатов с разными конфигурациями не является изолированным тестом размера модели. Веса уже установлены, в репозиторий не включаются.

## Артефакты и вывод
Сырые ответы и таблицы находятся в `results/`, отчёт DOCX в `report/`. `lms_models.png` является отрисовкой настоящего вывода CLI, а не фотографией окна. RAM/VRAM измеряются для всей системы, не только процесса модели; энергия не измерена. Наличие правдоподобного JSON не означает верный вывод: прототип дал ложные тревоги на спокойном журнале, а обычный restart nginx связал с DDoS без оснований. Нужна проверка человеком. Модель не выполняет рекомендованные команды.

Журналы искусственные; внешний адрес заменён на TEST-NET-3 203.0.113.7. Локальный API фактически слушал 127.0.0.1. Прототип передаёт не более 200 строк только локальному серверу, не облаку. Не подавайте реальные секреты, не открывайте API наружу. При большом контексте/слабой машине снижайте нагрузку, а не запускайте несколько весов одновременно.

Измеренный runtime второй модели: llama.cpp-win-x86_64-nvidia-cuda12-avx2 2.64.0 (поле runtime исходного API), LM Studio CLI commit 07b7252.
