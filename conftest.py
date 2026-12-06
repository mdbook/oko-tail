def pytest_addoption(parser):
    parser.addoption("--shots", default=None, help="save the browser layout checks' screenshots in this directory")
