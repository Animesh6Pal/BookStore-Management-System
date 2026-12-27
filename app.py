import pandas as pd
import psycopg2
import streamlit as st
from bookstore import connect_db

ADMIN_PASSWORD = "admin123"

st.set_page_config(
    page_title="Book Store Management",
    page_icon="",
    layout="wide",
)


# -------------------- DATABASE HELPERS --------------------

def fetch_df(query, params=None):
    conn = connect_db()
    cur = conn.cursor()
    try:
        cur.execute(query, params or ())
        rows = cur.fetchall()
        cols = [desc[0] for desc in cur.description]
        return pd.DataFrame(rows, columns=cols)
    finally:
        cur.close()
        conn.close()


def add_user_db(username, email):
    username = username.strip()
    email = email.strip() or None
    if not username:
        return False, "Username cannot be empty."

    conn = connect_db()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO users (username, email)
            VALUES (%s, %s)
            RETURNING user_id;
            """,
            (username, email),
        )
        new_id = cur.fetchone()[0]
        conn.commit()
        return True, f"Registered '{username}' with user_id = {new_id}."
    except psycopg2.IntegrityError:
        conn.rollback()
        return False, "That username or email already exists."
    finally:
        cur.close()
        conn.close()


def borrow_book_db(user_id, book_id):
    conn = connect_db()
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT book_name, price, stock_qty FROM books WHERE book_id = %s;",
            (book_id,),
        )
        book = cur.fetchone()
        if not book:
            return False, "Book not found."

        book_name, price, stock = book
        if stock <= 0:
            return False, f"'{book_name}' is out of stock."

        cur.execute(
            """
            INSERT INTO borrow_records (book_id, user_id, price)
            VALUES (%s, %s, %s)
            RETURNING borrow_id;
            """,
            (book_id, user_id, price),
        )
        borrow_id = cur.fetchone()[0]

        cur.execute(
            "UPDATE books SET stock_qty = stock_qty - 1 WHERE book_id = %s AND stock_qty > 0;",
            (book_id,),
        )
        if cur.rowcount == 0:
            conn.rollback()
            return False, f"'{book_name}' just went out of stock."

        conn.commit()
        return True, f"Borrowed '{book_name}' for ₹{float(price):.2f} (borrow_id = {borrow_id})."
    except psycopg2.IntegrityError:
        conn.rollback()
        return False, "Invalid user or book selected."
    finally:
        cur.close()
        conn.close()


def return_book_db(borrow_id):
    conn = connect_db()
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT book_id, return_date FROM borrow_records WHERE borrow_id = %s;",
            (borrow_id,),
        )
        record = cur.fetchone()
        if not record:
            return False, "Borrow record not found."

        book_id, returned_on = record
        if returned_on is not None:
            return False, f"Already returned on {returned_on}."

        cur.execute(
            "UPDATE borrow_records SET return_date = CURRENT_DATE WHERE borrow_id = %s;",
            (borrow_id,),
        )
        cur.execute(
            "UPDATE books SET stock_qty = stock_qty + 1 WHERE book_id = %s;",
            (book_id,),
        )
        conn.commit()
        return True, f"Returned borrow_id = {borrow_id}. Stock updated!"
    except Exception as e:
        conn.rollback()
        return False, f"Error returning book: {e}"
    finally:
        cur.close()
        conn.close()


def add_book_db(book_name, author, genre, isbn, price, rating, language, pages, publisher, stock_qty):
    conn = connect_db()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO books (
                book_name, author, genre, isbn, price,
                rating, language, pages, publisher, stock_qty
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING book_id;
            """,
            (
                book_name.strip(),
                author.strip(),
                genre.strip() or "General",
                isbn.strip() or "N/A",
                price,
                rating,
                language.strip() or "English",
                pages,
                publisher.strip() or "Unknown",
                stock_qty,
            ),
        )
        new_id = cur.fetchone()[0]
        conn.commit()
        return True, f"Added '{book_name.strip()}' with book_id = {new_id}."
    except Exception as e:
        conn.rollback()
        return False, f"Could not add book: {e}"
    finally:
        cur.close()
        conn.close()


def update_book_db(book_id, new_price, new_stock):
    conn = connect_db()
    cur = conn.cursor()
    try:
        cur.execute(
            "UPDATE books SET price = %s, stock_qty = %s WHERE book_id = %s;",
            (new_price, new_stock, book_id),
        )
        conn.commit()
        return True, f"Updated book_id = {book_id} (₹{new_price:.2f}, stock: {new_stock})."
    except Exception as e:
        conn.rollback()
        return False, f"Could not update book: {e}"
    finally:
        cur.close()
        conn.close()


def delete_book_db(book_id):
    conn = connect_db()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM books WHERE book_id = %s;", (book_id,))
        conn.commit()
        return True, f"Deleted book_id = {book_id}."
    except Exception as e:
        conn.rollback()
        return False, f"Could not delete book: {e}"
    finally:
        cur.close()
        conn.close()


# FLASH MESSAGE HELPERS

def set_flash(level, message):
    st.session_state["flash"] = (level, message)


def show_flash():
    if "flash" in st.session_state:
        level, msg = st.session_state.pop("flash")
        if level == "success":
            st.success(msg)
        else:
            st.error(msg)


# USER SECTION 

def render_user_portal():
    st.title("Book Store — User Portal")
    show_flash()

    # Select current user or register a new one
    users_df = fetch_df("SELECT user_id, username, email FROM users ORDER BY user_id;")

    col_pick, col_new = st.columns([2, 1])
    active_user_id = None

    with col_pick:
        if users_df.empty:
            st.info("No users registered yet. Add one on the right to get started.")
        else:
            user_map = {
                int(r["user_id"]): f"[{int(r['user_id'])}] {r['username']}"
                for _, r in users_df.iterrows()
            }
            active_user_id = st.selectbox(
                "Acting as user",
                options=list(user_map.keys()),
                format_func=lambda uid: user_map[uid],
            )

    with col_new:
        with st.expander("➕ New user? Register"):
            with st.form("register_user_form", clear_on_submit=True):
                new_uname = st.text_input("Username")
                new_email = st.text_input("Email (optional)")
                if st.form_submit_button("Register"):
                    ok, msg = add_user_db(new_uname, new_email)
                    set_flash("success" if ok else "error", msg)
                    st.rerun()

    tab_search, tab_borrow, tab_return = st.tabs(
        ["🔍 Search Books", "📖 Borrow a Book", "↩️ Return a Book"]
    )

    # TAB 1: SEARCH 
    with tab_search:
        c1, c2, c3 = st.columns([2, 1, 1])
        keyword = c1.text_input("Search by title or author", placeholder="e.g., Harry Potter, Tolkien")

        genres_df = fetch_df("SELECT DISTINCT genre FROM books WHERE genre IS NOT NULL ORDER BY genre;")
        genre_options = ["All Genres"] + genres_df["genre"].tolist()
        selected_genre = c2.selectbox("Genre", genre_options)

        sort_map = {
            "Title (A–Z)": "book_name ASC",
            "Rating (High to Low)": "rating DESC NULLS LAST, book_name ASC",
            "Price (Low to High)": "price ASC",
            "Price (High to Low)": "price DESC",
        }
        sort_choice = c3.selectbox("Sort by", list(sort_map.keys()))

        conditions = []
        params = []
        if keyword.strip():
            conditions.append("(book_name ILIKE %s OR author ILIKE %s)")
            like_val = f"%{keyword.strip()}%"
            params.extend([like_val, like_val])
        if selected_genre != "All Genres":
            conditions.append("genre = %s")
            params.append(selected_genre)

        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        query = f"""
            SELECT book_id, book_name, author, genre, rating, pages, publisher, price, stock_qty
            FROM books
            {where_sql}
            ORDER BY {sort_map[sort_choice]}
            LIMIT 100;
        """
        books_df = fetch_df(query, params)
        st.caption(f"Showing {len(books_df)} book(s) (capped at 100 per search)")
        st.dataframe(books_df, hide_index=True)

    # TAB 2: BORROW
    with tab_borrow:
        if active_user_id is None:
            st.warning("Register or select a user above before borrowing a book.")
        else:
            in_stock_df = fetch_df(
                """
                SELECT book_id, book_name, author, price, stock_qty
                FROM books
                WHERE stock_qty > 0
                ORDER BY book_name;
                """
            )
            if in_stock_df.empty:
                st.warning("All books are currently out of stock.")
            else:
                book_map = {
                    int(r["book_id"]): (
                        f"[{int(r['book_id'])}] {r['book_name']} — {r['author']} "
                        f"| ₹{float(r['price']):.2f} ({int(r['stock_qty'])} left)"
                    )
                    for _, r in in_stock_df.iterrows()
                }
                chosen_book_id = st.selectbox(
                    "Choose an available book",
                    options=list(book_map.keys()),
                    format_func=lambda bid: book_map[bid],
                )
                if st.button("Confirm Borrow", type="primary"):
                    ok, msg = borrow_book_db(active_user_id, chosen_book_id)
                    set_flash("success" if ok else "error", msg)
                    st.rerun()

    # TAB 3: RETURN
    with tab_return:
        if active_user_id is None:
            st.warning("Register or select a user above to view borrows.")
        else:
            active_df = fetch_df(
                """
                SELECT br.borrow_id, b.book_id, b.book_name, br.price, br.date_borrowed
                FROM borrow_records br
                JOIN books b ON br.book_id = b.book_id
                WHERE br.user_id = %s AND br.return_date IS NULL
                ORDER BY br.date_borrowed DESC;
                """,
                (active_user_id,),
            )

            st.subheader("Currently Borrowed")
            if active_df.empty:
                st.info("No active borrows right now.")
            else:
                st.dataframe(active_df, hide_index=True)
                borrow_map = {
                    int(r["borrow_id"]): (
                        f"Borrow #{int(r['borrow_id'])} — {r['book_name']} "
                        f"(borrowed {r['date_borrowed']})"
                    )
                    for _, r in active_df.iterrows()
                }
                chosen_borrow_id = st.selectbox(
                    "Select a book to return",
                    options=list(borrow_map.keys()),
                    format_func=lambda rid: borrow_map[rid],
                )
                if st.button("Return Book", type="primary"):
                    ok, msg = return_book_db(chosen_borrow_id)
                    set_flash("success" if ok else "error", msg)
                    st.rerun()

            st.subheader("Borrow History")
            history_df = fetch_df(
                """
                SELECT br.borrow_id, b.book_id, b.book_name, br.price, br.date_borrowed, br.return_date
                FROM borrow_records br
                JOIN books b ON br.book_id = b.book_id
                WHERE br.user_id = %s
                ORDER BY br.borrow_id DESC;
                """,
                (active_user_id,),
            )
            if history_df.empty:
                st.caption("No borrow history yet.")
            else:
                st.dataframe(history_df, hide_index=True)


# -------------------- MANAGER (ADMIN) SECTION --------------------

def render_admin_portal():
    st.title("🛠️ Book Store — Admin")

    # Simple password gate for the admin section
    if not st.session_state.get("admin_logged_in", False):
        st.info("Enter the manager password to access inventory, users, and reports.")
        with st.form("admin_login_form"):
            pw = st.text_input("Admin password", type="password")
            if st.form_submit_button("Login", type="primary"):
                if pw == ADMIN_PASSWORD:
                    st.session_state["admin_logged_in"] = True
                    st.rerun()
                else:
                    st.error("Incorrect password.")
        return

    show_flash()
    if st.sidebar.button("Log out of Admin"):
        st.session_state["admin_logged_in"] = False
        st.rerun()

    # Summary KPI cards
    stats_df = fetch_df(
        """
        SELECT
            (SELECT COUNT(*) FROM books) AS total_titles,
            (SELECT COALESCE(SUM(stock_qty), 0) FROM books) AS total_copies,
            (SELECT COUNT(*) FROM users) AS total_users,
            (SELECT COUNT(*) FROM borrow_records WHERE return_date IS NULL) AS active_borrows,
            (SELECT COALESCE(SUM(price), 0) FROM borrow_records) AS total_revenue;
        """
    )
    stats = stats_df.iloc[0]

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Unique Titles", int(stats["total_titles"]))
    m2.metric("Copies in Stock", int(stats["total_copies"]))
    m3.metric("Users", int(stats["total_users"]))
    m4.metric("Active Borrows", int(stats["active_borrows"]))
    m5.metric("Total Revenue", f"₹{float(stats['total_revenue']):,.2f}")

    tab_dash, tab_books, tab_records, tab_users = st.tabs(
        ["📊 Reports", "📦 Manage Books", "🧾 All Interactions", "👥 Users"]
    )

    # --- TAB 1: REPORTS ---
    with tab_dash:
        st.subheader("Top Borrowed Books")
        top_df = fetch_df(
            """
            SELECT b.book_id, b.book_name, COUNT(br.borrow_id) AS times_borrowed,
                   SUM(br.price) AS revenue
            FROM borrow_records br
            JOIN books b ON br.book_id = b.book_id
            GROUP BY b.book_id, b.book_name
            ORDER BY times_borrowed DESC, revenue DESC
            LIMIT 10;
            """
        )
        if top_df.empty:
            st.info("No borrows recorded yet.")
        else:
            st.dataframe(top_df, hide_index=True)

        st.subheader("Low Stock Alert (2 or fewer copies)")
        low_df = fetch_df(
            """
            SELECT book_id, book_name, author, genre, price, stock_qty
            FROM books
            WHERE stock_qty <= 2
            ORDER BY stock_qty ASC, book_name;
            """
        )
        if low_df.empty:
            st.success("All books have healthy stock (more than 2 copies).")
        else:
            st.dataframe(low_df, hide_index=True)

    # --- TAB 2: MANAGE BOOKS ---
    with tab_books:
        st.subheader("Add a New Book")
        with st.form("add_book_form", clear_on_submit=True):
            r1c1, r1c2 = st.columns(2)
            b_name = r1c1.text_input("Book Name *")
            b_author = r1c2.text_input("Author *")

            r2c1, r2c2, r2c3 = st.columns(3)
            b_genre = r2c1.text_input("Genre", value="Fiction")
            b_isbn = r2c2.text_input("ISBN")
            b_lang = r2c3.text_input("Language", value="English")

            r3c1, r3c2, r3c3, r3c4 = st.columns(4)
            b_price = r3c1.number_input("Price (₹)", min_value=1.0, value=299.0, step=10.0)
            b_rating = r3c2.number_input("Rating (0–5)", min_value=0.0, max_value=5.0, value=4.0, step=0.1)
            b_pages = r3c3.number_input("Pages", min_value=1, value=250, step=10)
            b_stock = r3c4.number_input("Starting Stock", min_value=0, value=5, step=1)

            b_pub = st.text_input("Publisher")

            if st.form_submit_button("Add Book", type="primary"):
                if not b_name.strip() or not b_author.strip():
                    st.error("Book Name and Author are required.")
                else:
                    ok, msg = add_book_db(
                        b_name, b_author, b_genre, b_isbn, b_price,
                        b_rating, b_lang, int(b_pages), b_pub, int(b_stock),
                    )
                    set_flash("success" if ok else "error", msg)
                    st.rerun()

        st.divider()
        all_books_df = fetch_df(
            "SELECT book_id, book_name, price, stock_qty FROM books ORDER BY book_name;"
        )
        if not all_books_df.empty:
            edit_map = {
                int(r["book_id"]): f"[{int(r['book_id'])}] {r['book_name']}"
                for _, r in all_books_df.iterrows()
            }
            st.subheader("Update or Delete Existing Book")
            selected_id = st.selectbox(
                "Select a book",
                options=list(edit_map.keys()),
                format_func=lambda bid: edit_map[bid],
            )
            row = all_books_df[all_books_df["book_id"] == selected_id].iloc[0]

            u1, u2 = st.columns(2)
            with u1:
                with st.form("update_book_form"):
                    new_price = st.number_input(
                        "New Price (₹)",
                        min_value=1.0,
                        value=float(row["price"]),
                        step=10.0,
                        key=f"price_{selected_id}",
                    )
                    new_stock = st.number_input(
                        "New Stock Quantity",
                        min_value=0,
                        value=int(row["stock_qty"]),
                        step=1,
                        key=f"stock_{selected_id}",
                    )
                    if st.form_submit_button("Update Book"):
                        ok, msg = update_book_db(selected_id, new_price, int(new_stock))
                        set_flash("success" if ok else "error", msg)
                        st.rerun()

            with u2:
                st.warning("Deleting a book also deletes its linked borrow records.")
                if st.button("Delete Selected Book"):
                    ok, msg = delete_book_db(selected_id)
                    set_flash("success" if ok else "error", msg)
                    st.rerun()

    # --- TAB 3: ALL INTERACTIONS ---
    with tab_records:
        status_filter = st.radio(
            "Filter records",
            ["All", "Currently Borrowed", "Returned"],
            horizontal=True,
        )
        where_clause = ""
        if status_filter == "Currently Borrowed":
            where_clause = "WHERE br.return_date IS NULL"
        elif status_filter == "Returned":
            where_clause = "WHERE br.return_date IS NOT NULL"

        interactions_df = fetch_df(
            f"""
            SELECT
                br.borrow_id,
                b.book_id,
                b.book_name,
                u.user_id,
                u.username,
                br.price,
                br.date_borrowed,
                br.return_date
            FROM borrow_records br
            JOIN books b ON br.book_id = b.book_id
            JOIN users u ON br.user_id = u.user_id
            {where_clause}
            ORDER BY br.borrow_id DESC;
            """
        )
        if interactions_df.empty:
            st.info("No matching borrow records.")
        else:
            st.dataframe(interactions_df, hide_index=True)

            unreturned = interactions_df[interactions_df["return_date"].isna()]
            if not unreturned.empty:
                st.subheader("Force-Mark as Returned")
                ret_map = {
                    int(r["borrow_id"]): f"#{int(r['borrow_id'])} — {r['book_name']} ({r['username']})"
                    for _, r in unreturned.iterrows()
                }
                admin_ret_id = st.selectbox(
                    "Choose active borrow",
                    options=list(ret_map.keys()),
                    format_func=lambda rid: ret_map[rid],
                )
                if st.button("Mark Returned"):
                    ok, msg = return_book_db(admin_ret_id)
                    set_flash("success" if ok else "error", msg)
                    st.rerun()

    # --- TAB 4: USERS ---
    with tab_users:
        st.subheader("Registered Users")
        users_summary_df = fetch_df(
            """
            SELECT
                u.user_id,
                u.username,
                u.email,
                u.joined_at,
                COUNT(br.borrow_id) AS total_borrows
            FROM users u
            LEFT JOIN borrow_records br ON u.user_id = br.user_id
            GROUP BY u.user_id, u.username, u.email, u.joined_at
            ORDER BY u.user_id;
            """
        )
        st.dataframe(users_summary_df, hide_index=True)

        st.subheader("Add a User")
        with st.form("admin_add_user", clear_on_submit=True):
            au_name = st.text_input("Username")
            au_email = st.text_input("Email (optional)")
            if st.form_submit_button("Add User"):
                ok, msg = add_user_db(au_name, au_email)
                set_flash("success" if ok else "error", msg)
                st.rerun()


# -------------------- SIDEBAR NAVIGATION --------------------

st.sidebar.title("Navigation")
section = st.sidebar.radio("Go to", ["User Portal", "Manager (Admin)"])

if section == "User Portal":
    render_user_portal()
else:
    render_admin_portal()
