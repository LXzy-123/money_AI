import streamlit as st
import sqlite3
import pandas as pd
import requests
import json
from datetime import datetime, date
import plotly.express as px
import calendar

# ==================== 1. 页面基础设置与 CSS 精装修 ====================
st.set_page_config(page_title="大学生AI财务管家", page_icon="💰", layout="wide")

st.markdown("""
<style>
    /* 全局背景色改成高级的淡灰蓝色 */
    .stApp { background-color: #f4f7f6; }
    /* 顶部标题栏美化 */
    h1 { color: #1E3A8A; font-family: 'Helvetica Neue', sans-serif; font-weight: 700; padding-bottom: 20px; }
    /* 指标卡（Metric）的美化：加白底、圆角、阴影、左侧装饰线 */
    [data-testid="stMetric"] {
        background-color: white; padding: 15px; border-radius: 15px;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.05); border-left: 5px solid #3B82F6;
    }
    /* 按钮美化：圆角、渐变色、悬停动画 */
    .stButton>button {
        background-image: linear-gradient(to right, #4facfe 0%, #00f2fe 100%);
        color: white; border-radius: 20px; border: none; padding: 10px 24px;
        font-weight: bold; transition: all 0.3s ease;
    }
    .stButton>button:hover { transform: scale(1.05); box-shadow: 0 4px 15px rgba(0, 242, 254, 0.4); }
    /* 聊天框美化 */
    [data-testid="stChatMessage"] { background-color: white; border-radius: 15px; padding: 10px; box-shadow: 0 2px 4px rgba(0,0,0,0.02); }
</style>
""", unsafe_allow_html=True)

st.title("💰 大学生 AI 智能财务管家 (Pro Max)")
st.write("结合大模型、SQLite数据库与多维数据分析，专为大学生打造。")

# ==================== 2. 数据库初始化 ====================
conn = sqlite3.connect('money_ai.db', check_same_thread=False)
c = conn.cursor()
# 账单表
c.execute('''CREATE TABLE IF NOT EXISTS records
             (id INTEGER PRIMARY KEY AUTOINCREMENT, item TEXT, amount REAL, category TEXT, date TEXT)''')
# 攒钱计划表
c.execute('''CREATE TABLE IF NOT EXISTS goals
             (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, target REAL, saved REAL, deadline TEXT)''')
conn.commit()

# ==================== 3. AI 大脑与执行函数 ====================
api_key = "你的智谱API_KEY" # ⚠️⚠️⚠️ 务必替换成你自己的Key！

def call_llm(prompt):
    url = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
    try:
        resp = requests.post(url, headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                             json={"model": "glm-4-flash", "messages": [{"role": "user", "content": prompt}], "temperature": 0.1}, timeout=15)
        return resp.json()['choices'][0]['message']['content']
    except Exception as e:
        return f"API错误: {e}"

def ai_agent_brain(user_text):
    today = datetime.now().strftime("%Y-%m-%d")
    prompt = f"""
    你是一个记账中枢。今天是 {today}。
    分析用户输入，严格输出JSON：
    1. 记账 (action:"add")：提取项目、金额、类别(餐饮/交通/购物/娱乐/学习/其他)。
    2. 查账 (action:"query")：提取查询时间(today/month/all)。
    3. 删账 (action:"delete")：提取要删的项目。
    4. 闲聊 (action:"chat")。
    输出示例：{{"action":"add", "data":[{{"item":"黄焖鸡","amount":20,"category":"餐饮"}}], "reply":"已记录。"}}
    用户输入：{user_text}
    """
    result = call_llm(prompt).replace("```json", "").replace("```", "").strip()
    try:
        return json.loads(result)
    except:
        return {"action": "chat", "data": "", "reply": "我没太听懂，能再说一遍吗？"}

def execute_action(action, data):
    date_today = datetime.now().strftime("%Y-%m-%d")
    if action == "add":
        for record in data:
            c.execute("INSERT INTO records (item, amount, category, date) VALUES (?, ?, ?, ?)",
                      (record['item'], record['amount'], record['category'], date_today))
        conn.commit()
        st.rerun()
    elif action == "query":
        df = pd.read_sql_query("SELECT * FROM records", conn)
        today_df = df[df['date'] == date_today]
        this_month_df = df[df['date'].str.startswith(date_today[:7])]
        if data == "today": return f"今天消费 {today_df['amount'].sum()} 元，共 {len(today_df)} 笔。"
        elif data == "month": return f"本月消费 {this_month_df['amount'].sum()} 元，共 {len(this_month_df)} 笔。"
        else: return f"总消费 {df['amount'].sum()} 元，共 {len(df)} 笔。"
    elif action == "delete":
        c.execute("DELETE FROM records WHERE item LIKE ?", (f"%{data}%",))
        conn.commit()
        st.rerun()

# ==================== 4. 侧边栏 ====================
st.sidebar.header("⚙️ 财务管理设置")
budget = st.sidebar.number_input("本月生活费总额 (元):", min_value=0, value=2000, step=100)
st.sidebar.markdown("---")
st.sidebar.subheader("🚨 专款限额预警")
limit_food = st.sidebar.slider("餐饮预算限额 (元)", 0, 2000, 800, 50)
limit_fun = st.sidebar.slider("娱乐购物限额 (元)", 0, 2000, 500, 50)

# ==================== 5. 主体：五个功能标签页 ====================
tab_chat, tab_dashboard, tab_goal, tab_aa, tab_ai_roast = st.tabs(
    ["💬 AI 智能记账", "📊 多维财务看板", "🎯 攒钱计划", "🤝 宿舍 AA 算账", "🔥 AI 毒舌点评"])

# ---------------- Tab 1: AI 聊天记账 ----------------
with tab_chat:
    if "messages" not in st.session_state:
        st.session_state.messages = [{"role": "assistant", "content": "你好！我是你的财务管家。你可以对我说：‘今天中午吃面20，另外网易云音乐自动续费了15元’。"}]
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]): st.write(msg["content"])
    
    if user_input := st.chat_input("输入你的开销或问题..."):
