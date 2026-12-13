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

async def handle_ping(request):
    return web.Response(text="Bot is alive!")

async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    print(f"🌐 Web server started on port {port}")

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
            models_to_try = ["gemini-2.5-flash", "gemini-2.5-flash-lite"]
            last_error = None

            for model_name in models_to_try:
                try:
                    response = gemini_client.models.generate_content(
                        model=model_name,
                        contents=user_prompt,
                        config=types.GenerateContentConfig(
                            system_instruction=SYSTEM_PROMPT
                        )
                    )
                    reply_text = response.text
                    for i in range(0, len(reply_text), 1900):
                        await message.reply(reply_text[i:i+1900])
                    return
                except Exception as e:
                    last_error = e
                    if "503" in str(e) or "UNAVAILABLE" in str(e):
                        await asyncio.sleep(1)
                        continue
                    break

            await message.reply(f"❌ 伺服器目前有點塞車，請稍後再試一次！（{last_error}）")

async def main():
    await start_web_server()
    async with client:
        await client.start(DISCORD_TOKEN)

if __name__ == "__main__":
    asyncio.run(main())
