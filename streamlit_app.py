import streamlit as st
import sqlite3
import hashlib
import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

# --- Page Config ---
st.set_page_config(page_title="TravelMind AI", page_icon="✈️", layout="centered")

# --- Gemini Configuration ---
# First try to get the key from Streamlit Secrets (for cloud deployment), then local environment, then placeholder
API_KEY = None
try:
    if "GEMINI_API_KEY" in st.secrets:
        API_KEY = st.secrets["GEMINI_API_KEY"]
except Exception:
    pass

if not API_KEY:
    API_KEY = os.getenv("GEMINI_API_KEY", "AIzaSyBr3WHymiX1seHNvofYne438Cv5l-lno-o")
    
try:
    genai.configure(api_key=API_KEY)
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
except Exception as e:
    st.error(f"Failed to configure Gemini API: {e}")

# --- Database Setup ---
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
        db.commit()

init_db()

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# --- Session State Management ---
if "user_id" not in st.session_state:
    st.session_state["user_id"] = None
if "username" not in st.session_state:
    st.session_state["username"] = None

# --- UI Functions ---
def logout():
    st.session_state["user_id"] = None
    st.session_state["username"] = None
    st.rerun()

def clear_chat():
    with get_db() as db:
        db.execute("DELETE FROM chat_history WHERE user_id=?", (st.session_state["user_id"],))
        db.commit()
    st.rerun()

# --- Login & Signup ---
if not st.session_state["user_id"]:
    st.title("✈️ TravelMind")
    st.subheader("Your Personal AI Tour Guide")
    
    tab1, tab2 = st.tabs(["Log In", "Sign Up"])
    
    with tab1:
        st.markdown("### Welcome Back")
        login_email = st.text_input("Email", key="login_email")
        login_pwd = st.text_input("Password", type="password", key="login_pwd")
        if st.button("Log In"):
            if login_email and login_pwd:
                with get_db() as db:
                    user = db.execute("SELECT * FROM users WHERE email=? AND password=?",
                                      (login_email, hash_password(login_pwd))).fetchone()
                    if user:
                        st.session_state["user_id"] = user["id"]
                        st.session_state["username"] = user["username"]
                        st.success("Logged in successfully!")
                        st.rerun()
                    else:
                        st.error("Invalid email or password.")
            else:
                st.warning("Please fill out all fields.")

    with tab2:
        st.markdown("### Create an Account")
        reg_user = st.text_input("Username", key="reg_user")
        reg_email = st.text_input("Email", key="reg_email")
        reg_pwd = st.text_input("Password", type="password", key="reg_pwd")
        if st.button("Sign Up"):
            if reg_user and reg_email and reg_pwd:
                if len(reg_pwd) < 6:
                    st.error("Password must be at least 6 characters.")
                else:
                    try:
                        with get_db() as db:
                            db.execute("INSERT INTO users (username, email, password) VALUES (?,?,?)",
                                       (reg_user, reg_email, hash_password(reg_pwd)))
                            db.commit()
                            user = db.execute("SELECT * FROM users WHERE username=?", (reg_user,)).fetchone()
                            st.session_state["user_id"] = user["id"]
                            st.session_state["username"] = user["username"]
                            st.success("Account created successfully!")
                            st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("Username or email already exists.")
            else:
                st.warning("Please fill out all fields.")
else:
    # --- Main Chatbot Interface ---
    user_id = st.session_state["user_id"]
    
    # Sidebar
    with st.sidebar:
        st.title(f"Hello, {st.session_state['username']}! 👋")
        st.markdown("---")
        st.markdown("### Quick Plans")
        if st.button("🛕 2D Varanasi ₹5K"):
            st.session_state["quick_prompt"] = "Plan 2 days in Varanasi under 5000"
        if st.button("🗼 3D Paris $500"):
            st.session_state["quick_prompt"] = "Plan 3 days in Paris under $500"
        if st.button("🌸 4D Tokyo Budget"):
            st.session_state["quick_prompt"] = "Plan 4 days in Tokyo on a budget"
            
        st.markdown("### Explore")
        if st.button("🍛 Mumbai Food"):
            st.session_state["quick_prompt"] = "Best street food in Mumbai"
        if st.button("🏨 Dubai Hotels"):
            st.session_state["quick_prompt"] = "Luxury hotels in Dubai"
            
        st.markdown("---")
        st.button("🗑️ Clear Chat", on_click=clear_chat)
        st.button("Sign Out", on_click=logout)

    st.title("TravelMind AI 🗺️")
    
    # Load chat history from DB
    with get_db() as db:
        history_rows = db.execute(
            "SELECT role, message FROM chat_history WHERE user_id=? ORDER BY id ASC",
            (user_id,)
        ).fetchall()
        
    # Render chat history
    if not history_rows:
        st.info("Start chatting with TravelMind by typing a destination below, or click a quick plan in the sidebar!")
    
    for row in history_rows:
        # Streamlit roles are generally 'user' or 'assistant'
        st_role = "user" if row["role"] == "user" else "assistant"
        with st.chat_message(st_role):
            st.markdown(row["message"])
            
    # Input Handling
    user_input = st.chat_input("Ask anything... e.g. 'Plan 3 days in Paris under $500'")
    
    # Check if a quick prompt was clicked
    if "quick_prompt" in st.session_state:
        user_input = st.session_state["quick_prompt"]
        del st.session_state["quick_prompt"]

    if user_input:
        # Render user message instantly
        with st.chat_message("user"):
            st.markdown(user_input)
            
        # Format history for Gemini (max last 20 messages to prevent token limits)
        gemini_history = []
        for row in history_rows[-20:]:
            role = "user" if row["role"] == "user" else "model"
            gemini_history.append({"role": role, "parts": [row["message"]]})
            
        # Get response
        with st.chat_message("assistant"):
            with st.spinner("TravelMind is planning..."):
                try:
                    chat_session = model.start_chat(history=gemini_history)
                    response = chat_session.send_message(user_input)
                    reply = response.text
                except Exception as e:
                    reply = f"Oops! I'm having trouble connecting right now. (Error: {e})"
                st.markdown(reply)
                
        # Save to DB
        with get_db() as db:
            db.execute("INSERT INTO chat_history (user_id, role, message) VALUES (?,?,?)",
                       (user_id, "user", user_input))
            db.execute("INSERT INTO chat_history (user_id, role, message) VALUES (?,?,?)",
                       (user_id, "bot", reply))
            db.commit()
            
        st.rerun()
