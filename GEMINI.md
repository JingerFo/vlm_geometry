# Правила проекта для агента

- Запускайте Python через `.venv\Scripts\python.exe`.
- Не переписывайте физическое ядро в `src/atmosphere.py`, `src/cdmin_calc.py` и `src/aircraft_geometry.py` без отдельной необходимости.
- Соблюдайте палитру и правила из `requirements/DESIGN.md`; обозначайте единицы измерения по ГОСТ.
- Для файлов используйте `pathlib.Path` и `encoding="utf-8"`.
- Перед изменением интерфейса проверяйте запуск `pytest -v tests/`.
