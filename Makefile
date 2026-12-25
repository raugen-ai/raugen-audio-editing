raugen-audio-editing/install: ## Audio: install
	@python3 -m venv $(PWD)/modules/raugen-audio-editing/.venv
	@$(PWD)/modules/raugen-audio-editing/.venv/bin/pip install -r $(PWD)/modules/raugen-audio-editing/requirements.txt
	@$(PWD)/modules/raugen-audio-editing/.venv/bin/pip install -e $(PWD)/modules/raugen-audio-editing

raugen-audio-editing/test: ## Audio: test
	@cd $(PWD)/modules/raugen-audio-editing && QT_QPA_PLATFORM=offscreen .venv/bin/pytest

raugen-audio-editing/run: ## Audio: run
	@cd $(PWD)/modules/raugen-audio-editing && .venv/bin/python -m raugen_audio_editing

raugen-audio-editing/package: ## Audio: build the package for this system
	@cd $(PWD)/modules/raugen-audio-editing && .venv/bin/pip install -e ".[pack]" && .venv/bin/python packaging/build.py
