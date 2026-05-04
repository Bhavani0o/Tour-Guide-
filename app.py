from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import sqlite3
import hashlib
import os
import json
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = os.urandom(24)

import markdown
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY", "AIzaSyBr3WHymiX1seHNvofYne438Cv5l-lno-o")
genai.configure(api_key=API_KEY)

# Set up the model
generation_config = {
  "temperature": 0.7,
  "top_p": 0.95,
  "top_k": 64,
  "max_output_tokens": 8192,
}

model = genai.GenerativeModel(
  model_name="gemini-2.5-flash",
  generation_config=generation_config,
  system_instruction="You are TravelMind, an expert, enthusiastic, and highly knowledgeable travel guide AI. You specialize in planning trips, recommending local foods, suggesting hotels across all budgets, and giving weather insights for any destination in the world.\n\nAlways format your responses beautifully using Markdown. Use emojis generously to make the text vibrant.\nIf the user asks for a trip plan, always include:\n- A brief exciting introduction to the destination.\n- A day-by-day itinerary.\n- Suggested hotels (budget, mid-range, luxury).\n- Must-try local food.\n- Estimated budget.\n\nKeep your tone helpful, welcoming, and concise but informative."
)

import markdown

@app.template_filter('markdown_nl')
def markdown_nl_filter(text):
    if not text:
        return ""
    # Convert newlines to <br> if needed, or use markdown
    # A simple way is to use markdown with nl2br extension
    return markdown.markdown(text, extensions=['nl2br'])


# ─────────────────────────────────────────────
# DATABASE SETUP
# ─────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                message TEXT NOT NULL,
                timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS user_preferences (
                user_id INTEGER PRIMARY KEY,
                preferred_budget TEXT,
                visited_places TEXT DEFAULT '[]',
                last_destination TEXT,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        db.commit()

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# ─────────────────────────────────────────────
# AI RESPONSE BUILDER
# ─────────────────────────────────────────────

def build_response(user_message, user_id):
    db = get_db()
    # Fetch chat history to give the LLM context
    history_rows = db.execute(
        "SELECT role, message FROM chat_history WHERE user_id=? ORDER BY id ASC LIMIT 20",
        (user_id,)
    ).fetchall()
    db.close()
    
    # Convert history to the format expected by Gemini
    gemini_history = []
    for row in history_rows:
        role = "user" if row["role"] == "user" else "model"
        # We only pass text content back
        gemini_history.append({"role": role, "parts": [row["message"]]})
        
    try:
        chat_session = model.start_chat(history=gemini_history)
        response = chat_session.send_message(user_message)
        return response.text
    except Exception as e:
        return f"Oops! I'm having trouble connecting to my travel brain right now. Please make sure the Gemini API key is configured correctly in the backend. (Error: {str(e)})"

# ─────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("chatbot"))
    return redirect(url_for("login"))

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        if not username or not email or not password:
            return render_template("signup.html", error="All fields are required.")
        if len(password) < 6:
            return render_template("signup.html", error="Password must be at least 6 characters.")
        db = get_db()
        try:
            db.execute("INSERT INTO users (username, email, password) VALUES (?,?,?)",
                       (username, email, hash_password(password)))
            db.commit()
            user = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("chatbot"))
        except sqlite3.IntegrityError:
            return render_template("signup.html", error="Username or email already exists.")
        finally:
            db.close()
    return render_template("signup.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email=? AND password=?",
                          (email, hash_password(password))).fetchone()
        db.close()
        if user:
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("chatbot"))
        return render_template("login.html", error="Invalid email or password.")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/chatbot")
def chatbot():
    if "user_id" not in session:
        return redirect(url_for("login"))
    db = get_db()
    history = db.execute(
        "SELECT role, message, timestamp FROM chat_history WHERE user_id=? ORDER BY id DESC LIMIT 30",
        (session["user_id"],)
    ).fetchall()
    prefs = db.execute("SELECT * FROM user_preferences WHERE user_id=?", (session["user_id"],)).fetchone()
    db.close()
    history = list(reversed(history))
    return render_template("chatbot.html",
                           username=session["username"],
                           history=history,
                           prefs=prefs)

@app.route("/api/chat", methods=["POST"])
def api_chat():
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json()
    user_msg = data.get("message", "").strip()
    if not user_msg:
        return jsonify({"error": "Empty message"}), 400

    response = build_response(user_msg, session["user_id"])
    response_html = markdown_nl_filter(response)

    db = get_db()
    db.execute("INSERT INTO chat_history (user_id, role, message) VALUES (?,?,?)",
               (session["user_id"], "user", user_msg))
    db.execute("INSERT INTO chat_history (user_id, role, message) VALUES (?,?,?)",
               (session["user_id"], "bot", response))
    db.commit()
    db.close()

    return jsonify({"response": response_html})

@app.route("/api/clear_history", methods=["POST"])
def clear_history():
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    db = get_db()
    db.execute("DELETE FROM chat_history WHERE user_id=?", (session["user_id"],))
    db.commit()
    db.close()
    return jsonify({"success": True})

if __name__ == "__main__":
    init_db()
    app.run(debug=True)