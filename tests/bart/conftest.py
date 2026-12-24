import pytest


@pytest.fixture(scope="session")
def bart():
    try:
        from bart import bart as command

        command(1, "ones 2 1 1")
    except Exception as error:
        pytest.skip(f"BART is not available: {error}")
    return command
