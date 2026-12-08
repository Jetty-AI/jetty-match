PY ?= python3
VENV = .venv
BIN = $(VENV)/bin

$(BIN)/jetty-match:
	$(PY) -m venv $(VENV)
	nice -n 10 $(BIN)/pip install -q -e ".[dev]"

install: $(BIN)/jetty-match

run: install
	nice -n 10 $(BIN)/jetty-match serve --port 8000

test: install
	nice -n 10 $(BIN)/pytest -q

eval: install
	$(BIN)/python -m jetty_match.evaluate --gate
	$(BIN)/jetty-match eval

demo: install
	$(BIN)/jetty-match demo

.PHONY: install run test eval demo
