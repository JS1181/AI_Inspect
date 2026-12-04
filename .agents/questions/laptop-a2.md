# laptop-a2 report (T6 follow-up, branch feat/main-config)
- src/ai_inspect/__main__.py now uses config.load_config + build_orchestrator (mock|real by AI_INSPECT_* env). --root overrides cfg.root; --device/--session kept. config.py untouched.
- Added tests/test_gui.py::test_main_builds_orchestrator_from_config (default env -> MockTurntable).
- pytest (PYTHONPATH=src): 18 passed.
- /cost: UNKNOWN. No questions.
