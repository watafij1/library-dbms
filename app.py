import os

import psycopg
import streamlit as st
from psycopg import errors
from psycopg.rows import dict_row


def query(statement, parameters=None):
    with psycopg.connect(
        dbname=os.getenv("PGDATABASE", "library_db"),
        connect_timeout=5,
        row_factory=dict_row,
    ) as connection:
        return connection.execute(statement, parameters).fetchall()


def catalog():
    st.header("Catalog")
    search = st.text_input("Search by title, author, or ISBN")
    books = query(
        """
        SELECT title AS "Title", authors AS "Authors", isbn AS "ISBN",
               available_copies AS "Available", total_copies AS "Total copies"
        FROM book_catalog
        WHERE title ILIKE %(search)s OR authors ILIKE %(search)s
           OR isbn ILIKE %(search)s
        ORDER BY title, isbn
        """,
        {"search": f"%{search.strip()}%"},
    )
    if books:
        st.dataframe(books, hide_index=True, width="stretch")
    else:
        st.info("No matching books.")


def members():
    st.header("Members")
    with st.form("register_member"):
        name = st.text_input("Name")
        email = st.text_input("Email")
        submitted = st.form_submit_button("Register member", type="primary")

    if submitted:
        try:
            added = query(
                """
                INSERT INTO members (name, email) VALUES (%s, %s)
                ON CONFLICT (email) DO NOTHING
                RETURNING member_id
                """,
                (name.strip(), email.strip().lower()),
            )
        except errors.CheckViolation:
            st.warning("Enter a name and a valid email address.")
        else:
            if added:
                st.success("Member registered.")
            else:
                st.warning("A member already uses that email address.")

    registered = query(
        """
        SELECT member_id AS "Member ID", name AS "Name", email AS "Email"
        FROM members ORDER BY name, member_id
        """
    )
    if registered:
        st.dataframe(registered, hide_index=True, width="stretch")


def checkout():
    st.header("Checkout")
    borrower_options = {
        row["member_id"]: f"{row['name']} ({row['email']})"
        for row in query("SELECT member_id, name, email FROM members ORDER BY name, member_id")
    }
    copy_options = {
        row["copy_id"]: f"{row['title']} ({row['barcode']})"
        for row in query("SELECT copy_id, title, barcode FROM available_copies ORDER BY title, barcode")
    }
    if not borrower_options or not copy_options:
        st.info("Checkout requires a registered member and an available copy.")
        return

    with st.form("checkout"):
        member_id = st.selectbox(
            "Member", list(borrower_options), index=None, format_func=borrower_options.__getitem__
        )
        copy_id = st.selectbox(
            "Copy", list(copy_options), index=None, format_func=copy_options.__getitem__
        )
        submitted = st.form_submit_button("Check out for 14 days", type="primary")

    if submitted:
        if member_id is None or copy_id is None:
            st.warning("Choose a member and a copy.")
            return
        try:
            query("SELECT checkout_book(%s, %s)", (copy_id, member_id))
        except errors.UniqueViolation:
            st.warning("That copy was just checked out. Choose another available copy.")
        except errors.ForeignKeyViolation:
            st.warning("The selected member or copy is no longer available.")
        else:
            st.session_state["notice"] = "Copy checked out."
            st.rerun()


def loan_table(loans):
    st.dataframe(
        loans,
        hide_index=True,
        width="stretch",
        column_config={
            "loan_id": "Loan ID",
            "title": "Title",
            "barcode": "Copy barcode",
            "member_name": "Borrower",
            "due_date": "Due date",
            "days_overdue": "Days overdue",
        },
    )


def returns():
    st.header("Returns")
    loans = query(
        """
        SELECT loan_id, title, barcode, member_name, due_date
        FROM open_loans ORDER BY due_date, loan_id
        """
    )
    if not loans:
        st.info("There are no open loans.")
        return

    options = {
        row["loan_id"]: f"{row['title']} ({row['barcode']}) · {row['member_name']}"
        for row in loans
    }
    with st.form("return_copy"):
        loan_id = st.selectbox("Open loan", list(options), index=None, format_func=options.__getitem__)
        submitted = st.form_submit_button("Return copy", type="primary")

    if submitted:
        if loan_id is None:
            st.warning("Choose an open loan.")
        else:
            result = query("SELECT return_book(%s) AS loan_id", (loan_id,))
            if result[0]["loan_id"] is None:
                st.warning("That loan has already been closed.")
            else:
                st.session_state["notice"] = "Copy returned."
                st.rerun()

    loan_table(loans)


def overdue():
    st.header("Overdue loans")
    loans = query(
        """
        SELECT loan_id, title, barcode, member_name, due_date, days_overdue
        FROM overdue_loans ORDER BY due_date, loan_id
        """
    )
    if loans:
        loan_table(loans)
    else:
        st.info("There are no overdue loans.")


def main():
    st.set_page_config(page_title="Library Management", layout="wide")
    st.title("Library Management")
    pages = {
        "Catalog": catalog,
        "Members": members,
        "Checkout": checkout,
        "Returns": returns,
        "Overdue loans": overdue,
    }
    selected = st.sidebar.radio("Navigation", list(pages))
    notice = st.session_state.pop("notice", None)
    if notice:
        st.success(notice)

    try:
        pages[selected]()
    except psycopg.OperationalError:
        st.error("Could not connect to PostgreSQL. Start the database and check the setup in the README.")
    except errors.UndefinedTable:
        st.error("The library tables are missing. Load the schema and sample data using the README.")


if __name__ == "__main__":
    main()
