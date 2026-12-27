import ast
import pandas as pd

data = pd.read_csv('data.csv')

new_data = data[['title', 'author', 'genres', 'isbn', 'price',
                 'rating', 'language', 'pages', 'publisher']].copy()

new_data = new_data[new_data['language'] == 'English'].copy()

new_data['price'] = pd.to_numeric(new_data['price'])
new_data['rating'] = pd.to_numeric(new_data['rating'])
new_data['pages'] = pd.to_numeric(new_data['pages'])

new_data = new_data.dropna(subset=['title', 'author', 'price', 'rating', 'pages'])
new_data = new_data[
    (new_data['price'] > 0) &
    (new_data['pages'] > 0) &
    (new_data['rating'] >= 0) & (new_data['rating'] <= 5)
].copy()
new_data = new_data.drop_duplicates(subset=['title'])

def first_genre(val):
    try:
        items = ast.literal_eval(str(val))
        return items[0] if isinstance(items, list) and items else 'General'
    except (ValueError, SyntaxError):
        return 'General'

new_data['genres'] = new_data['genres'].apply(first_genre)
new_data['isbn'] = new_data['isbn'].fillna('N/A').astype(str).str.slice(0, 20)
new_data['publisher'] = new_data['publisher'].fillna('Unknown').astype(str).str.strip()
new_data['language'] = new_data['language'].fillna('Unknown').astype(str).str.strip()
new_data['pages'] = new_data['pages'].astype(int)
new_data['rating'] = new_data['rating'].round(2)

new_data['price'] = (new_data['price'] * 85).round(2)

new_data = new_data.rename(columns={'title': 'book_name', 'genres': 'genre'})
new_data = new_data[['book_name', 'author', 'genre', 'isbn', 'price',
                     'rating', 'language', 'pages', 'publisher']].head(300)

new_data.to_csv('clean_books.csv', index=False)

print(f"Saved {len(new_data)} clean books!")
print(new_data.head())
