PYTHON ?= python3

.PHONY: validate unit bootstrap-dify eval chat-help

validate:
	$(PYTHON) scripts/validate_assets.py

unit:
	PYTHONPATH=src:. $(PYTHON) -m unittest discover -s tests -p 'test_*.py'

bootstrap-dify:
	$(PYTHON) scripts/bootstrap_dify.py

eval:
	npx promptfoo@latest eval -c promptfoo/promptfooconfig.yaml

chat-help:
	$(PYTHON) scripts/chat_once.py --help
