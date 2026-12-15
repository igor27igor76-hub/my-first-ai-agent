import telebot
from openai import OpenAI
import json
import datetime
import os
import threading
from flask import Flask

# ===== НАСТРОЙКИ =====
API_KEY = os.environ.get("API_KEY")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")

# Настройка ИИ
client = OpenAI(
    api_key=API_KEY,
    base_url="https://openrouter.ai/api/v1"
)

# Настройка бота
bot = telebot.TeleBot(TELEGRAM_TOKEN)

# ===== ИНСТРУМЕНТЫ =====
def calculate_average(grades_str):
    try:
        word_to_num = {
            "один": 1, "два": 2, "три": 3, "четыре": 4, "пять": 5,
            "шесть": 6, "семь": 7, "восемь": 8, "девять": 9, "десять": 10
        }
        parts = [x.strip().lower() for x in grades_str.split(",")]
        grades = []
        for p in parts:
            if p in word_to_num:
                grades.append(word_to_num[p])
            else:
                grades.append(int(p))
        return str(sum(grades) / len(grades))
    except:
        return "Ошибка: введите числа через запятую, например '5, 4, 3' или 'пять, четыре, три'"

def get_current_time():
    return datetime.datetime.now().strftime("%H:%M:%S")

tools = [
    {
        "type": "function",
        "function": {
            "name": "calculate_average",
            "description": "Вычисляет средний балл из списка оценок.",
            "parameters": {
                "type": "object",
                "properties": {
                    "grades_str": {"type": "string", "description": "Оценки через запятую"}
                },
                "required": ["grades_str"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "Возвращает текущее время.",
            "parameters": {"type": "object", "properties": {}}
        }
    }
]

# ===== ОБРАБОТЧИК СООБЩЕНИЙ =====
@bot.message_handler(commands=['start'])
def start_message(message):
    bot.reply_to(message, "Привет! Я твой ИИ-помощник. Напиши мне вопрос, например: 'Посчитай средний балл: 5, 4, 3' или 'Сколько времени?'")

@bot.message_handler(func=lambda message: True)
def handle_message(message):
    user_text = message.text
    print(f"Пользователь написал: {user_text}")
    
    messages = [
        {"role": "system", "content": "Ты — дружелюбный помощник. Отвечай кратко."},
        {"role": "user", "content": user_text}
    ]
    
    try:
        response = client.chat.completions.create(
            model="openrouter/free",
            messages=messages,
            tools=tools
        )
        msg = response.choices[0].message
        
        if msg.tool_calls:
            for tool_call in msg.tool_calls:
                func_name = tool_call.function.name
                args = json.loads(tool_call.function.arguments)
                
                if func_name == "calculate_average":
                    result = calculate_average(args["grades_str"])
                elif func_name == "get_current_time":
                    result = get_current_time()
                else:
                    result = "Неизвестный инструмент"
                
                messages.append(msg)
                messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": result})
            
            final_response = client.chat.completions.create(
                model="openrouter/free",
                messages=messages
            )
            bot.reply_to(message, final_response.choices[0].message.content)
        else:
            bot.reply_to(message, msg.content)
            
    except Exception as e:
        bot.reply_to(message, f"Ошибка: {e}")

# ===== ВЕБ-СЕРВЕР ДЛЯ RENDER =====
app = Flask(__name__)

@app.route('/')
def index():
    return "Бот работает!"

def run_web():
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 10000)))

threading.Thread(target=run_web, daemon=True).start()

print("Бот запущен!")
bot.infinity_polling()
