.PHONY: test demo check digest dashboard clean

test:
	python3 -m unittest discover -s tests -v

demo:
	python3 scripts/run_demo.py

demo-keep:
	python3 scripts/run_demo.py --keep

check:
	python3 -B scripts/check_hub_integrity.py --hub examples/fullstack-webapp
	python3 -B scripts/check_hub_integrity.py --hub examples/modular-service

digest:
	python3 -B scripts/generate_digest.py --hub examples/fullstack-webapp
	python3 -B scripts/generate_digest.py --hub examples/modular-service

dashboard:
	python3 -B scripts/generate_dashboard.py --hub examples/fullstack-webapp
	python3 -B scripts/generate_dashboard.py --hub examples/modular-service

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
