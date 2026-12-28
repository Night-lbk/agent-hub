.PHONY: test demo check digest dashboard clean

test:
	python3 -m unittest discover -s tests -v

demo:
	python3 scripts/run_demo.py

demo-keep:
	python3 scripts/run_demo.py --keep

check:
	python3 scripts/check_hub_integrity.py --hub examples/fullstack-webapp
	python3 scripts/check_hub_integrity.py --hub examples/distributed-rpc

digest:
	python3 scripts/generate_digest.py --hub examples/fullstack-webapp
	python3 scripts/generate_digest.py --hub examples/distributed-rpc

dashboard:
	python3 scripts/generate_dashboard.py --hub examples/fullstack-webapp
	python3 scripts/generate_dashboard.py --hub examples/distributed-rpc

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
