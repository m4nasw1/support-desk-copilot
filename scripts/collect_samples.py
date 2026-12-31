"""Collect 20 sample items: 10 Streamlit help articles and 10 past tickets.

Run from the project folder: python scripts/collect_samples.py

The items are listed in scripts/sample_sources.json. Each ticket names the comment
that answers it, because a person has to judge that. The result is saved in
data/samples.jsonl, one JSON object per line. Git ignores that folder.
"""

import json
import re
import sys
from pathlib import Path

import httpx2

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCES_FILE = PROJECT_ROOT / "scripts" / "sample_sources.json"
OUTPUT_FILE = PROJECT_ROOT / "data" / "samples.jsonl"

DOCS_URL = "https://raw.githubusercontent.com/streamlit/docs"
ISSUES_URL = "https://api.github.com/repos/streamlit/streamlit/issues"

# Matches code blocks (```...```) and inline code (`...`).
CODE = re.compile(r"(```.*?```|`[^`\n]+`)", re.DOTALL)


def remove_personal_details(text: str, usernames: list[str]) -> str:
    """Replace usernames, emails, home folder names and IP addresses in links.

    It cannot recognise every real name, so a person must still read the result.
    """
    # The ending must be letters, so package.git@v1.1.0 is not taken for an email.
    text = re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)*\.[A-Za-z]{2,}", "[email]", text)
    # C:\Users\maria\app and /home/maria/app both contain a person's name.
    text = re.sub(r"(?i)([a-z]:\\+users\\+|/users/|/home/)[^\\/\s\"'<>:]+", r"\1[user]", text)
    text = re.sub(r"(https?://)(?!127\.0\.0\.1)\d+\.\d+\.\d+\.\d+", r"\1[ip]", text)
    for name in usernames:
        text = re.sub(rf"(?i)@?(?<![\w-]){re.escape(name)}(?![\w-])", "[user]", text)

    # Other @mentions. Skip code, where @st.dialog is Python and not a person.
    parts = CODE.split(text)
    for i in range(0, len(parts), 2):  # odd positions are code
        parts[i] = re.sub(r"(?<![\w/.\[])@[A-Za-z0-9][A-Za-z0-9-]*", "[user]", parts[i])
    return "".join(parts)


def clean_issue_body(body: str) -> str:
    """Remove the form's checklist, empty sections and images."""
    body = body.replace("\r\n", "\n")
    body = re.sub(r"\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)", "", body)  # image links
    body = re.sub(r"!\[[^\]]*\]\([^)]*\)|<img[^>]*>", "", body)  # images
    sections = re.split(r"^(?=### )", body, flags=re.MULTILINE)
    kept = []
    for section in sections:
        heading, _, content = section.partition("\n")
        if heading.startswith(("### Checklist", "### Is this a regression")):
            continue
        if content.strip() in ("", "_No response_") and heading.startswith("### "):
            continue
        kept.append(section.strip())
    return "\n\n".join(kept).strip()


def find_version(body: str) -> str | None:
    """Return the Streamlit version from the issue form, or None if it is missing."""
    match = re.search(r"Streamlit version:\s*v?(\d+\.\d+(?:\.\d+)?)", body, re.IGNORECASE)
    return match[1] if match else None


def make_article(markdown: str) -> dict:
    """Turn a docs file into a help article in our format."""
    _, front_matter, text = markdown.replace("\r\n", "\n").split("---\n", 2)
    title = re.search(r"^title: (.+)$", front_matter, re.MULTILINE)[1].strip()
    slug = re.search(r"^slug: (.+)$", front_matter, re.MULTILINE)[1].strip()
    return {
        "id": "doc-" + slug.rsplit("/", 1)[-1],
        "type": "help_article",
        "title": title,
        "text": remove_personal_details(text.strip(), []),
        "source_url": "https://docs.streamlit.io" + slug,
        "licence": "Apache-2.0",
    }


def make_ticket(issue: dict, answer: dict) -> dict:
    """Turn a GitHub issue and its answer into a past ticket in our format."""
    if not answer["issue_url"].endswith(f"/{issue['number']}"):
        raise ValueError(f"Comment {answer['id']} is not on issue {issue['number']}")
    names = [issue["user"]["login"], answer["user"]["login"]]
    body = issue["body"] or ""
    answer_text = re.sub(r"!\[[^\]]*\]\([^)]*\)|<img[^>]*>", "", answer["body"])
    return {
        "id": f"issue-{issue['number']}",
        "type": "past_ticket",
        "title": remove_personal_details(issue["title"].strip(), names),
        "question": remove_personal_details(clean_issue_body(body), names),
        "answer": remove_personal_details(answer_text.replace("\r\n", "\n").strip(), names),
        "product_version": find_version(body),
        "created_at": issue["created_at"],
        "source_url": issue["html_url"],
        # Probably Apache-2.0, but not certain. See DECISIONS.md.
        "licence": "Apache-2.0 (assumed)",
    }


def main() -> None:
    sources = json.loads(SOURCES_FILE.read_text(encoding="utf-8"))
    items = []
    with httpx2.Client(timeout=20) as client:

        def get(url: str) -> httpx2.Response:
            response = client.get(url)
            response.raise_for_status()
            return response

        try:
            for path in sources["articles"]:
                url = f"{DOCS_URL}/{sources['docs_commit']}/content/knowledge-base/{path}.md"
                items.append(make_article(get(url).text))
            for ticket in sources["tickets"]:
                issue = get(f"{ISSUES_URL}/{ticket['issue']}").json()
                answer = get(f"{ISSUES_URL}/comments/{ticket['answer_comment']}").json()
                items.append(make_ticket(issue, answer))
        except httpx2.HTTPError as error:
            # GitHub allows 60 requests an hour without a login. We use 20.
            sys.exit(f"Download failed, nothing was saved: {error}\n"
                     "If it says 403 or 429, wait an hour and try again.")

    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    lines = [json.dumps(item, ensure_ascii=False) + "\n" for item in items]
    OUTPUT_FILE.write_text("".join(lines), encoding="utf-8", newline="\n")
    print(f"Saved {len(items)} items to {OUTPUT_FILE.relative_to(PROJECT_ROOT)}")
    print("Now read them: automatic cleaning can miss personal details.")


if __name__ == "__main__":
    main()
