PYTHON ?= python3

.PHONY: validate unit bootstrap-dify build-index chat chat-help eval-local eval-dify

validate:
	$(PYTHON) scripts/validate_assets.py

unit:
	PYTHONPATH=src:. $(PYTHON) -m unittest discover -s tests -p 'test_*.py'

bootstrap-dify:
	$(PYTHON) scripts/bootstrap_dify.py

build-index:
	$(PYTHON) scripts/build_index.py --persona-id yalom

chat:
	PYTHONPATH=src:. $(PYTHON) -m depthloom.cli.yalom --persona-id yalom

eval-local:
	npx promptfoo@latest eval -c promptfoo/promptfooconfig.yaml

eval-dify:
	npx promptfoo@latest eval -c promptfoo/promptfooconfig.dify.yaml

chat-help:
	$(PYTHON) scripts/chat_once.py --help
