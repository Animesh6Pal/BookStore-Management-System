import psycopg2

def connect_db():
    return psycopg2.connect(
        host="localhost",
        port=5432,
        dbname="BookStore_Management",
        user="postgres",
        password="postsql",  
    )


def search_books(keyword):
    conn = connect_db()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT book_id, book_name, author, price, stock_qty
            FROM books
            WHERE book_name ILIKE %s
            ORDER BY book_id
            LIMIT 10;
            """,
            (f"%{keyword}%",),
        )
        rows = cur.fetchall()

        if not rows:
            print("No books found.")
            return

        for row in rows:
            book_id, name, author, price, stock = row
            print(f"[{book_id}] {name} — {author} | ₹{price} | Stock: {stock}")
    finally:
        cur.close()
        conn.close()


def add_user(username, email):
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
        user_id = cur.fetchone()[0]
        conn.commit()
        print(f"Added user '{username}' with user_id = {user_id}")
    except psycopg2.IntegrityError:
        conn.rollback()
        print(f"Username '{username}' or email '{email}' already exists.")
    finally:
        cur.close()
        conn.close()

# Test
#if __name__ == "__main__":
#    search_books("Harry")
#    add_user("animesh", "animesh@example.com")

def borrow_book(user_id, book_id):
    conn = connect_db()
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT book_name, price, stock_qty FROM books WHERE book_id = %s;",
            (book_id,),
        )
        book = cur.fetchone()

        if not book:
            print(f"No book found with book_id = {book_id}.")
            return

        book_name, price, stock = book
        if stock <= 0:
            print(f"Sorry, '{book_name}' is out of stock.")
            return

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
            "UPDATE books SET stock_qty = stock_qty - 1 WHERE book_id = %s;",
            (book_id,),
        )

        conn.commit()
        print(f"Borrowed '{book_name}' (₹{price}) | borrow_id = {borrow_id}")

    except psycopg2.IntegrityError:
        conn.rollback()
        print(f"Could not borrow: check that user_id = {user_id} exists.")
    finally:
        cur.close()
        conn.close()


def return_book(borrow_id):
    conn = connect_db()
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT book_id, return_date FROM borrow_records WHERE borrow_id = %s;",
            (borrow_id,),
        )
        record = cur.fetchone()

        if not record:
            print(f"No borrow record found with borrow_id = {borrow_id}.")
            return

        book_id, returned_on = record
        if returned_on is not None:
            print(f"Borrow ID {borrow_id} was already returned on {returned_on}.")
            return

        cur.execute(
            "UPDATE borrow_records SET return_date = CURRENT_DATE WHERE borrow_id = %s;",
            (borrow_id,),
        )
        cur.execute(
            "UPDATE books SET stock_qty = stock_qty + 1 WHERE book_id = %s;",
            (book_id,),
        )

        conn.commit()
        print(f"Returned borrow_id = {borrow_id}. Stock updated!")

    except Exception as e:
        conn.rollback()
        print("Error returning book:", e)
    finally:
        cur.close()
        conn.close()


def view_interactions():
    conn = connect_db()
    cur = conn.cursor()
    try:
        cur.execute(
            """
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
            ORDER BY br.borrow_id DESC;
            """
        )
        rows = cur.fetchall()

        if not rows:
            print("No borrow records yet.")
            return

        for row in rows:
            borrow_id, book_id, book_name, user_id, username, price, borrowed, returned = row
            status = returned if returned else "Not returned"
            print(
                f"#{borrow_id} | Book[{book_id}]: {book_name} | "
                f"User[{user_id}]: {username} | ₹{price} | "
                f"Borrowed: {borrowed} | Returned: {status}"
            )
    finally:
        cur.close()
        conn.close()

# Test 

#if __name__ == "__main__":
 #   borrow_book(user_id=1, book_id=2)
   # view_interactions()
   # search_books("Order of the Phoenix") 

#if __name__ == "__main__":
#    return_book(borrow_id=1)
#    view_interactions()
#    search_books("Order of the Phoenix")  # Should jump back to Stock: 5
