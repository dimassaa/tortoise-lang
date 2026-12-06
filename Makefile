PYTHON ?= python3

.PHONY: all gallery test check clean

all: gallery

gallery:
	$(PYTHON) tortoise.py gallery

test:
	$(PYTHON) -m unittest discover -s tests -v

check:
	$(PYTHON) tortoise.py check demos/tree.ft

clean:
	rm -f out/*.svg out/*.png out/index.html
