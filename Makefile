.PHONY: extract p1 p2 p3 p4 assets all test

extract:
	python scripts/extract_data.py

p1:
	python scripts/run_problem1.py

p2:
	python scripts/run_problem2.py

p3:
	python scripts/run_problem3.py

p4:
	python scripts/run_problem4.py

assets:
	python scripts/make_report_assets.py

all:
	python scripts/run_all.py

test:
	pytest -q
