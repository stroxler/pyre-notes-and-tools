from app import benchmark_markers
from app.utils import (
    generate_new_account_email,
    generate_reset_password_email,
    generate_test_email,
)

EXAMPLE_ADDRESS = "person@example.invalid"
FIXTURE_VALUE = "fixture"


def account_username() -> None:
    data = generate_new_account_email(
        EXAMPLE_ADDRESS, benchmark_markers.sample(), FIXTURE_VALUE
    )
    benchmark_markers.record(data.subject)  # oracle: + account-username


def account_recipient() -> None:
    data = generate_new_account_email(
        benchmark_markers.sample(), "person", FIXTURE_VALUE
    )
    benchmark_markers.record(data.subject)  # oracle: - account-recipient


def reset_username() -> None:
    data = generate_reset_password_email(
        EXAMPLE_ADDRESS, benchmark_markers.sample(), FIXTURE_VALUE
    )
    benchmark_markers.record(data.subject)  # oracle: + reset-username


def reset_template_value() -> None:
    data = generate_reset_password_email(
        EXAMPLE_ADDRESS, "person", benchmark_markers.sample()
    )
    benchmark_markers.record(data.subject)  # oracle: - reset-template-value


def test_recipient() -> None:
    data = generate_test_email(benchmark_markers.sample())
    benchmark_markers.record(data.subject)  # oracle: - test-recipient
