"""Compares a ticket's Streamlit version with the newest release."""

import httpx2
from packaging.version import InvalidVersion, Version

from backend.formats import VersionCheck

# PyPI is the public list of Python packages. No account is needed, and we send
# it nothing about the ticket or the customer.
PYPI_URL = "https://pypi.org/pypi/streamlit/json"


def get_latest_version() -> str:
    """Ask PyPI for the newest Streamlit version."""
    response = httpx2.get(PYPI_URL, timeout=10)
    response.raise_for_status()
    return response.json()["info"]["version"]


def compare_versions(ticket_version: str | None, latest_version: str) -> VersionCheck:
    """Say whether the ticket's version is up to date."""
    try:
        # Version knows that 1.9 is older than 1.10, and that 1.39 equals 1.39.0.
        outdated = Version(ticket_version or "") < Version(latest_version)
        status = "outdated" if outdated else "up_to_date"
    except InvalidVersion:  # empty, or not a version number
        status = "unknown"
    return VersionCheck(
        ticket_version=ticket_version, latest_version=latest_version, status=status
    )
