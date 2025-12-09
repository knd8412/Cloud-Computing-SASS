## Setup

1. Install dependencies:
```bash
   pip install -r tests/requirements-test.txt
```

2. Create mock Firebase credentials (for tests that need it):
```bash
   # Copy your firebase-key.json or create a mock one
   cp firebase-key.json tests/firebase-key-test.json
```

3. Run tests:
```bash
   python tests/run_tests.py
```