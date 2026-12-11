.PHONY: start test verify-ui eval

start:
python run.py

test:
pytest -q

verify-ui:
python scripts/capture_ui_screenshots.py

eval:
python eval/run_eval.py
