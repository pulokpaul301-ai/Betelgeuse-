import streamlit as st
import google.generativeai as genai
import sqlite3
import re
import pandas as pd

# --- ১. ডাটাবেস সেটআপ (Permanent Memory) ---
conn = sqlite3.connect('ai_database.db', check_same_thread=False)
c = conn.cursor()

# টেবিল তৈরি: ইউজার ক্রেডেনশিয়াল এবং মেমোরি
c.execute('''CREATE TABLE IF NOT EXISTS users 
             (username TEXT PRIMARY KEY, password TEXT, memory TEXT)''')
# টেবিল তৈরি: গ্লোবাল সেটিংস (বটের নাম ও সিক্রেট কোড)
c.execute('''CREATE TABLE IF NOT EXISTS settings 
             (key TEXT PRIMARY KEY, value TEXT)''')
conn.commit()

# ডিফল্ট সেটিংস সেট করা (যদি আগে না থাকে)
c.execute("INSERT OR IGNORE INTO settings VALUES ('admin_code', '©®℅^#1!')")
c.execute("INSERT OR IGNORE INTO settings VALUES ('bot_name', 'ডিজিটাল বন্ধু')")
conn.commit()

# --- ২. প্রয়োজনীয় ফাংশনসমূহ ---
def clean_input(text):
    """সব স্পেশাল ক্যারেক্টার মুছে ফেলে এবং ছোট হাতের অক্ষরে রূপান্তর করে"""
    return re.sub(r'[^\w\s]', '', text).lower().strip()

def get_setting(key):
    c.execute("SELECT value FROM settings WHERE key=?", (key,))
    return c.fetchone()[0]

# --- ৩. এআই কনফিগারেশন (Gemini API) ---
try:
    genai.configure(api_key=st.secrets["GOOGLE_API_KEY"])
    model = genai.GenerativeModel('gemini-pro')
except Exception as e:
    st.error("API Key missing! Please add GOOGLE_API_KEY in Settings > Secrets.")

# --- ৪. ইউজার ইন্টারফেস (Streamlit UI) ---
st.set_page_config(page_title="Personal AI Friend", layout="centered")

if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False

# --- লগইন ও সাইনআপ সেকশন ---
if not st.session_state.logged_in:
    st.title("🔐 Welcome to Your AI")
    auth_mode = st.radio("অপশন বেছে নিন", ["লগইন", "নতুন একাউন্ট"])
    
    user_id = st.text_input("ইউজার আইডি (Unique ID)")
    password = st.text_input("পাসওয়ার্ড", type="password")
    
    if auth_mode == "নতুন একাউন্ট":
        if st.button("সাইন আপ"):
            if user_id and password:
                try:
                    c.execute("INSERT INTO users VALUES (?, ?, ?)", (user_id, password, "{}"))
                    conn.commit()
                    st.success("একাউন্ট তৈরি হয়েছে! এবার লগইন করুন।")
                except:
                    st.error("এই আইডিটি ইতিমধ্যে কেউ নিয়েছে। অন্য একটি ট্রাই করুন।")
            else:
                st.warning("আইডি এবং পাসওয়ার্ড দুটিই দিন।")
                
    else: # লগইন মোড
        if st.button("লগইন"):
            c.execute("SELECT * FROM users WHERE username=? AND password=?", (user_id, password))
            if c.fetchone():
                st.session_state.logged_in = True
                st.session_state.username = user_id
                st.rerun()
            else:
                st.error("ভুল আইডি বা পাসওয়ার্ড!")

# --- চ্যাট এবং মেইন অ্যাপ্লিকেশন ---
else:
    bot_name = get_setting('bot_name')
    admin_code = get_setting('admin_code')
    
    # সাইডবারে লগআউট বাটন
    with st.sidebar:
        st.write(f"লগইন আছেন: **{st.session_state.username}**")
        if st.button("লগ আউট"):
            st.session_state.logged_in = False
            st.rerun()

    st.title(f"🤖 {bot_name}")
    st.info(f"হ্যালো {st.session_state.username}! আমি তোমার ব্যক্তিগত বন্ধু।")

    # চ্যাট হিস্ট্রি মেনটেইন করা
    if "messages" not in st.session_state:
        st.session_state.messages = []

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # ইউজার ইনপুট বক্স
    if prompt := st.chat_input("কিছু লিখুন..."):
        
        # --- ক) অ্যাডমিন সিক্রেট কোড চেক ---
        if prompt.strip() == admin_code:
            st.warning("⚠️ অ্যাডমিন প্যানেল সক্রিয় হয়েছে!")
            with st.expander("সেটিংস পরিবর্তন করুন"):
                new_name = st.text_input("বটের নাম পরিবর্তন করুন", value=bot_name)
                new_code = st.text_input("সিক্রেট কোড পরিবর্তন করুন", value=admin_code)
                if st.button("সব সেভ করুন"):
                    c.execute("UPDATE settings SET value=? WHERE key='bot_name'", (new_name,))
                    c.execute("UPDATE settings SET value=? WHERE key='admin_code'", (new_code,))
                    conn.commit()
                    st.success("সফলভাবে আপডেট হয়েছে! পেজ রিফ্রেশ দিন।")
        
        else:
            # সাধারণ চ্যাট প্রসেসিং
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)

            # টেক্সট ক্লিনিং (লজিকের জন্য)
            clean_prompt = clean_input(prompt)

            # --- খ) এআই রেসপন্স জেনারেশন ---
            with st.chat_message("assistant"):
                try:
                    # বটের নিজস্ব ব্যক্তিত্ব ও মেমোরি সেট করা
                    context = f"You are a friendly AI friend named {bot_name}. The user's ID is {st.session_state.username}. Always answer in Bengali unless asked otherwise. Be personal and kind."
                    
                    # Gemini API কল
                    full_query = f"{context} \nUser: {prompt}"
                    response = model.generate_content(full_query)
                    answer = response.text
                    
                    st.markdown(answer)
                    st.session_state.messages.append({"role": "assistant", "content": answer})
                except Exception as e:
                    st.error("এআই রেসপন্স দিতে পারছে না। দয়া করে API Key চেক করুন।")
