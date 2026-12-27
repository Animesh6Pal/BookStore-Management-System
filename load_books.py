import csv
import psycopg2

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    dbname="BookStore_Management",
    user="postgres",
    password="postsql", 
)
cur = conn.cursor()

try:
    with open("clean_books.csv", mode="r", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        count = 0

        for row in reader:
            cur.execute(
                """
                INSERT INTO books (
                    book_name, author, genre, isbn, price,
                    rating, language, pages, publisher
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
                """,
                (
                    row["book_name"],
                    row["author"],
                    row["genre"],
                    row["isbn"],
                    float(row["price"]),
                    float(row["rating"]),
                    row["language"],
                    int(row["pages"]),
                    row["publisher"],
                ),
            )
            count += 1

    conn.commit()
    print(f"Done! Inserted {count} books into BookStore_Management.")

except Exception as e:
    conn.rollback()
    print("Error loading books:", e)

finally:
    cur.close()
    conn.close()
