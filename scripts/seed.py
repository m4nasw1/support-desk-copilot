"""Add made-up customers, tickets and private past tickets for development.

Run from the project folder, after the migrations: python -m scripts.seed

It does nothing if there are already customers. It adds no users, because
password hashing comes with login in week 5.
"""

import psycopg

from backend.database import connect

CUSTOMERS = [
    {
        "name": "Acorn Analytics",
        "tickets": [
            ("App reloads my data every time", "Each click loads our big CSV file again "
             "and takes 20 seconds. How do I stop that?", "1.40.1"),
            ("ModuleNotFoundError after deploying", "The app works on my laptop, but "
             "online it says No module named 'plotly'.", None),
        ],
        "past_ticket": {
            "source_id": "seed-acorn-1",
            "title": "Sales dashboard shows old numbers",
            "question": "Our sales dashboard still shows yesterday's numbers.",
            "answer": "Your load_sales function used st.cache_data with no time limit. "
                      "We added ttl=3600, so it now refreshes every hour.",
        },
    },
    {
        "name": "Bluebird Books",
        "tickets": [
            ("Form loses what I typed", "When I switch pages, the text in my order form "
             "disappears. Can I keep it?", "1.42.0"),
            ("Where do I put my API key?", "I don't want our key to be visible in the "
             "code on GitHub.", "1.39.0"),
        ],
        "past_ticket": {
            "source_id": "seed-bluebird-1",
            "title": "Stock page cannot reach the warehouse database",
            "question": "The stock page stopped connecting to our warehouse database.",
            "answer": "The password had changed. You updated it in the app's secrets "
                      "settings and restarted the app.",
        },
    },
    {
        "name": "Cedar Clinic",
        "tickets": [
            ("Two buttons with the same name", "I get a duplicate element ID error when "
             "I add a second Save button.", "1.41.0"),
            ("Upload limit", "Staff cannot upload a 300 MB file. Can the limit be "
             "changed?", None),
        ],
        "past_ticket": {
            "source_id": "seed-cedar-1",
            "title": "Appointment table is too narrow",
            "question": "The appointment table is squashed in the middle of the page.",
            "answer": "We set layout='wide' in st.set_page_config for your "
                      "appointments app.",
        },
    },
]


def seed(connection: psycopg.Connection) -> bool:
    """Add the sample data. Return False if there were already customers."""
    if connection.execute("SELECT 1 FROM customers LIMIT 1").fetchone():
        return False

    for customer in CUSTOMERS:
        customer_id = connection.execute(
            "INSERT INTO customers (name) VALUES (%s) RETURNING id", [customer["name"]]
        ).fetchone()[0]

        for subject, body, version in customer["tickets"]:
            connection.execute(
                "INSERT INTO tickets (customer_id, subject, body, product_version) "
                "VALUES (%s, %s, %s, %s)",
                [customer_id, subject, body, version],
            )

        past = customer["past_ticket"]
        document_id = connection.execute(
            "INSERT INTO documents (source_id, type, title, licence, visibility, customer_id) "
            "VALUES (%s, 'past_ticket', %s, 'Made up by us', 'private', %s) RETURNING id",
            [past["source_id"], past["title"], customer_id],
        ).fetchone()[0]
        connection.execute(
            "INSERT INTO chunks (document_id, position, text) VALUES (%s, 0, %s)",
            [document_id, f"Question: {past['question']}\n\nAnswer: {past['answer']}"],
        )
    return True


def main() -> None:
    with connect() as connection:  # saves everything at the end, or nothing if it fails
        added = seed(connection)
    if added:
        print(f"Added {len(CUSTOMERS)} customers with their tickets and past tickets.")
    else:
        print("Nothing to do, there are already customers.")


if __name__ == "__main__":
    main()
