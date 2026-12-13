import os
import asyncio
import discord
from aiohttp import web
from google import genai
from google.genai import types

DISCORD_TOKEN = (os.getenv("DISCORD_TOKEN") or "").strip()
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()

gemini_client = genai.Client(api_key=GEMINI_API_KEY)

intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)

SYSTEM_PROMPT = "請一律使用台灣常用的繁體中文回覆所有問題，語氣自然親切，除非使用者明確要求翻譯成其他語言，否則不要使用英文或簡體中文。"

async def ask_gemini(prompt: str) -> str:
    models_to_try = ["gemini-2.5-flash", "gemini-2.5-flash-lite"]
    last_error = None
    for model_name in models_to_try:
        try:
            response = gemini_client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT
                )
            )
            return response.text
        except Exception as e:
            last_error = e
            if "503" in str(e) or "UNAVAILABLE" in str(e):
                await asyncio.sleep(1)
                continue
            break
    return f"❌ 伺服器目前有點塞車，請稍後再試一次！（{last_error}）"

# 獨立 App 前端介面 (PWA 支援手機加入主畫面與電腦安裝)
HTML_PAGE = """<!DOCTYPE html>
<html lang="zh-TW">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="屁眼 AI">
<title>屁眼 AI 應用程式</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
  body { background: #131314; color: #e3e3e3; display: flex; flex-direction: column; height: 100dvh; }
  header { background: #1e1f20; padding: 14px 18px; font-size: 18px; font-weight: bold; border-bottom: 1px solid #2d2e30; display: flex; align-items: center; gap: 10px; }
  #chat { flex: 1; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 12px; }
  .msg { max-width: 82%; padding: 12px 16px; border-radius: 16px; line-height: 1.5; white-space: pre-wrap; word-break: break-word; font-size: 15px; }
  .user { align-self: flex-end; background: #004a77; color: #fff; border-bottom-right-radius: 4px; }
  .bot { align-self: flex-start; background: #1e1f20; color: #e3e3e3; border-bottom-left-radius: 4px; border: 1px solid #2d2e30; }
  #input-area { display: flex; padding: 12px; background: #1e1f20; border-top: 1px solid #2d2e30; gap: 8px; }
  input { flex: 1; background: #2d2e30; border: none; color: #fff; padding: 12px 16px; border-radius: 24px; font-size: 16px; outline: none; }
  button { background: #a8c7fa; color: #041e49; border: none; padding: 0 20px; border-radius: 24px; font-weight: bold; font-size: 15px; cursor: pointer; }
  button:disabled { opacity: 0.5; }
</style>
</head>
<body>
  <header>🤖 屁眼 AI 應用程式</header>
  <div id="chat"><div class="msg bot">你好！我是屁眼 AI，有什麼問題都可以直接問我～</div></div>
  <div id="input-area">
    <input id="prompt" type="text" placeholder="輸入訊息..." autocomplete="off" />
    <button id="send" onclick="sendMsg()">傳送</button>
  </div>
<script>
  const chat = document.getElementById('chat');
  const input = document.getElementById('prompt');
  const btn = document.getElementById('send');
  input.addEventListener('keypress', e => { if (e.key === 'Enter') sendMsg(); });

  async function sendMsg() {
    const text = input.value.trim();
    if (!text) return;
    appendMsg(text, 'user');
    input.value = '';
    btn.disabled = true;
    const loading = appendMsg('思考中...', 'bot');
    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text })
      });
      const data = await res.json();
      loading.textContent = data.reply;
    } catch (e) {
      loading.textContent = '❌ 連線失敗，請稍後再試。';
    }
    btn.disabled = false;
    chat.scrollTop = chat.scrollHeight;
  }

  function appendMsg(text, cls) {
    const div = document.createElement('div');
    div.className = 'msg ' + cls;
    div.textContent = text;
    chat.appendChild(div);
    chat.scrollTop = chat.scrollHeight;
    return div;
  }
</script>
</body>
</html>"""

async def handle_index(request):
    return web.Response(text=HTML_PAGE, content_type="text/html")

async def handle_chat(request):
    data = await request.json()
    user_msg = (data.get("message") or "").strip()
    if not user_msg:
        return web.json_response({"reply": "請輸入問題內容！"})
    reply_text = await ask_gemini(user_msg)
    return web.json_response({"reply": reply_text})

async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_post("/api/chat", handle_chat)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    print(f"🌐 Web App & Bot server started on port {port}")

@client.event
async def on_ready():
    print(f"✅ 機器人已成功上線：{client.user}")

@client.event
async def on_message(message):
    if message.author == client.user:
        return
    if client.user in message.mentions:
        user_prompt = message.content.replace(f"<@{client.user.id}>", "").strip()
        if not user_prompt:
            await message.reply("找我有什麼事嗎？直接 @我 加上問題就可以了！")
            return
        async with message.channel.typing():
            reply_text = await ask_gemini(user_prompt)
            for i in range(0, len(reply_text), 1900):
                await message.reply(reply_text[i:i+1900])

async def main():
    await start_web_server()
    async with client:
        await client.start(DISCORD_TOKEN)

if __name__ == "__main__":
    asyncio.run(main())
