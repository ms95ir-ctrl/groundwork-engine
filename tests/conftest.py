def pytest_configure(config):
    config.addinivalue_line("markers", "starred: one of the 6 starred tools that must run end to end in demo mode")
