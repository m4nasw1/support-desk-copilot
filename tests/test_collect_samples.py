"""Tests for the sample collector. They use made-up text and no internet."""

import pytest

from scripts.collect_samples import (
    clean_issue_body,
    find_version,
    make_article,
    make_ticket,
    remove_personal_details,
)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Mail maria.k@example.co.uk now", "Mail [email] now"),
        (r"File C:\Users\maria\app.py", r"File C:\Users\[user]\app.py"),
        ("File /home/maria/app.py", "File /home/[user]/app.py"),
        ("File /Users/maria/app.py", "File /Users/[user]/app.py"),
        ("Thanks @some-one!", "Thanks [user]!"),
        ("see github.com/maria99/app", "see github.com/[user]/app"),
        ("External URL: http://203.0.113.7:8501", "External URL: http://[ip]:8501"),
    ],
)
def test_personal_details_are_removed(text, expected):
    assert remove_personal_details(text, ["maria99"]) == expected


def test_code_and_versions_are_kept():
    text = "Use `@st.fragment` in 1.40.1:\n```python\n@st.dialog('Hi')\ndef f(): ...\n```"
    assert remove_personal_details(text, ["maria99"]) == text


def test_package_version_link_is_not_an_email():
    text = "git+https://github.com/SomePackage.git@v1.1.0#egg=SomePackage"
    assert remove_personal_details(text, []) == text


def test_username_inside_code_is_removed():
    assert "maria99" not in remove_personal_details("```\nhi maria99\n```", ["maria99"])


def test_issue_form_is_cleaned():
    body = (
        "### Checklist\r\n\r\n- [x] I searched\r\n\r\n### Summary\r\n\r\nIt breaks\r\n\r\n"
        "![pic](https://example.com/a.png)\r\n\r\n### Steps To Reproduce\r\n\r\n_No response_\r\n"
    )
    assert clean_issue_body(body) == "### Summary\n\nIt breaks"


def test_version_is_found_or_none():
    assert find_version("- Streamlit version: 1.39.0\n- Python version: 3.9.1") == "1.39.0"
    assert find_version("- Python version: 3.9.1") is None


def test_article_has_our_fields():
    article = make_article("---\ntitle: How to X\nslug: /kb/how-to-x\n---\n\n# How to X\n\nDo Y.\n")
    assert article == {
        "id": "doc-how-to-x",
        "type": "help_article",
        "title": "How to X",
        "text": "# How to X\n\nDo Y.",
        "source_url": "https://docs.streamlit.io/kb/how-to-x",
        "licence": "Apache-2.0",
    }


ISSUE = {
    "number": 5,
    "title": "Broken",
    "body": "Help\n- Streamlit version: 1.39.0",
    "user": {"login": "maria99"},
    "created_at": "2024-01-01T00:00:00Z",
    "html_url": "https://github.com/streamlit/streamlit/issues/5",
}
ANSWER = {
    "id": 9,
    "body": "Hi @maria99, upgrade.",
    "user": {"login": "helper1"},
    "issue_url": "https://api.github.com/repos/streamlit/streamlit/issues/5",
}


def test_ticket_has_our_fields_and_no_username():
    ticket = make_ticket(ISSUE, ANSWER)
    assert list(ticket) == [
        "id", "type", "title", "question", "answer",
        "product_version", "created_at", "source_url", "licence",
    ]
    assert ticket["answer"] == "Hi [user], upgrade."
    assert ticket["product_version"] == "1.39.0"


def test_answer_from_another_issue_is_rejected():
    with pytest.raises(ValueError):
        make_ticket(ISSUE | {"number": 6}, ANSWER)
