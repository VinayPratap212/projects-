import sqlite3
from flask import Flask, render_template, request, session, redirect
import pandas as pd
import plotly.express as px

# ---------------- DATABASE ---------------- #
def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

# ---------------- APP INIT ---------------- #
app = Flask(__name__, static_folder='static', template_folder='templates')
app.secret_key = "mysecretkey"

# ---------------- CREATE TABLES (RUN ONCE) ---------------- #
conn = get_db_connection()

conn.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT
)
""")

conn.execute("""
CREATE TABLE IF NOT EXISTS saved_searches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    location TEXT,
    industry TEXT,
    rating REAL,
    type TEXT
)
""")

conn.execute("""
CREATE TABLE IF NOT EXISTS bookmarks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    company_name TEXT
)
""")

conn.commit()
conn.close()

# ---------------- LOAD DATA ---------------- #
try:
    data = pd.read_csv('all_cities_data.csv')
except FileNotFoundError:
    data = pd.DataFrame()

# ---------------- ROUTES ---------------- #

@app.route('/')
def title_page():
    return render_template('title.html')

@app.route('/home')
def home():
    locations = sorted(data['location'].dropna().unique())
    industries = sorted(data['industry'].dropna().unique())
    ratings = [1, 2, 3, 4, 5]
    types = sorted(data['type'].dropna().unique())
    return render_template('home.html', loc=locations, ind=industries, rat=ratings, type=types)
@app.route('/signup', methods=['GET'])
def signup_page():
    return render_template('signup.html')

@app.route('/signup', methods=['POST'])
def signup():
    username = request.form['username']
    password = request.form['password']

    conn = get_db_connection()

    try:
        conn.execute(
            "INSERT INTO users (username, password) VALUES (?, ?)",
            (username, password)
        )
        conn.commit()
        conn.close()

        # Signup successful → go back to auth page
        return redirect('/auth')

    except sqlite3.IntegrityError:
        conn.close()
        return "Username already exists. Please login instead."
@app.route('/auth')
def auth():
    return redirect('/login')




@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')

    # POST → login logic
    username = request.form['username']
    password = request.form['password']

    conn = get_db_connection()
    user = conn.execute(
        "SELECT * FROM users WHERE username=? AND password=?",
        (username, password)
    ).fetchone()
    conn.close()

    if user:
        session['user_id'] = user['id']
        session['username'] = user['username']
        return redirect('/home')

    return "Invalid credentials"


@app.route('/bookmark', methods=['POST'])
@app.route('/bookmark', methods=['POST'])
def bookmark():

    if 'user_id' not in session:
        return redirect('/login')

    company_name = request.form.get('company_name')

    conn = get_db_connection()

    existing = conn.execute(
        "SELECT * FROM bookmarks WHERE user_id=? AND company_name=?",
        (session['user_id'], company_name)
    ).fetchone()

    if not existing:
        conn.execute(
            "INSERT INTO bookmarks (user_id, company_name) VALUES (?, ?)",
            (session['user_id'], company_name)
        )
        conn.commit()

    conn.close()
    return redirect(request.referrer)

@app.route('/remove_bookmark', methods=['POST'])
def remove_bookmark():

    # Safety check
    if 'user_id' not in session:
        return redirect('/login')

    company_name = request.form.get('company_name')

    conn = get_db_connection()
    conn.execute(
        "DELETE FROM bookmarks WHERE user_id=? AND company_name=?",
        (session['user_id'], company_name)
    )
    conn.commit()
    conn.close()

    # Go back to previous page safely
    return redirect(request.referrer)

    

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect('/login')

    conn = get_db_connection()
    searches = conn.execute(
        "SELECT * FROM saved_searches WHERE user_id=?",
        (session['user_id'],)
    ).fetchall()
    conn.close()

    return render_template('dashboard.html',
                           username=session['username'],
                           searches=searches)

@app.route('/submit/', methods=['GET', 'POST'])
def submit():

    if request.method == 'GET':
        return redirect('/home')

    location = request.form.get('location')
    industry = request.form.get('industry')
    rating = float(request.form.get('rating'))
    job_type = request.form.get('type')
    action = request.form.get('action')

    filtered = data[
        (data['location'] == location) &
        (data['industry'] == industry) &
        (data['company_rating'] >= rating) &
        (data['type'] == job_type)
    ]

    if filtered.empty:
        return "<h2>No data found</h2>"

    # ---------------- TABLE ----------------
    if action == 'table':

        bookmarked = []

        if 'user_id' in session:
            conn = get_db_connection()
            bookmarked = [
                row['company_name']
                for row in conn.execute(
                    "SELECT company_name FROM bookmarks WHERE user_id=?",
                    (session['user_id'],)
                ).fetchall()
            ]
            conn.close()

        return render_template(
            'table.html',
            filtered_data=filtered,
            bookmarked=bookmarked
        )

    # ---------------- CHARTS ----------------
    fig1 = px.bar(filtered, x='company_name', y='company_rating',
                  title='Rating by Company')

    fig2 = px.histogram(filtered, x='company_rating',
                        title='Company Ratings Distribution')

    fig3 = px.histogram(filtered, x='years_old',
                        title='Distribution of Company Age')

    fig4 = px.pie(filtered, names='company_name',
                  values='company_rating',
                  title='Company Rating Share')

    fig5 = px.bar(filtered, x='size', y='company_rating',
                  title='Company Rating by Size')

    fig6 = px.scatter(filtered, x='years_old', y='company_rating',
                      title='Company Age vs Rating')

    return render_template(
        'visualization.html',
        fig1=fig1.to_html(full_html=False),
        fig2=fig2.to_html(full_html=False),
        fig3=fig3.to_html(full_html=False),
        fig4=fig4.to_html(full_html=False),
        fig5=fig5.to_html(full_html=False),
        fig6=fig6.to_html(full_html=False)
    )


    # charts logic (unchanged)

    # ================= CHARTS =================
    fig1 = px.bar(filtered, x='company_name', y='company_rating',
                  title='Rating by Company')

    fig2 = px.histogram(filtered, x='company_rating',
                        title='Company Ratings Distribution')

    fig3 = px.histogram(filtered, x='years_old',
                        title='Distribution of Company Age')

    fig4 = px.pie(filtered, names='company_name',
                  values='company_rating',
                  title='Company Rating Share')

    fig5 = px.bar(filtered, x='size', y='company_rating',
                  title='Company Rating by Size')

    fig6 = px.scatter(filtered, x='years_old', y='company_rating',
                      title='Company Age vs Rating')

    return render_template(
        'visualization.html',
        fig1=fig1.to_html(full_html=False),
        fig2=fig2.to_html(full_html=False),
        fig3=fig3.to_html(full_html=False),
        fig4=fig4.to_html(full_html=False),
        fig5=fig5.to_html(full_html=False),
        fig6=fig6.to_html(full_html=False)
    )


# ---------------- RUN ---------------- #
if __name__ == '__main__':
    app.run(debug=True, port=5004)
