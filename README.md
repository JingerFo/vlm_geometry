# VLM Geometry App

Настольное приложение PyQt5 для расчёта геометрии летательного аппарата, минимального профильного сопротивления и формирования автономного HTML-отчёта.

## Установка и запуск

```powershell
uv venv --python 3.11 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.venv\Scripts\python.exe run.py
```

В приложении нажмите «Загрузить эталонный конфиг», затем «Рассчитать и обновить». HTML-отчёт сохраняется в `results/` или по пути, выбранному в диалоге.

## Проверка

```powershell
.venv\Scripts\python.exe -m pytest -v tests/
```
