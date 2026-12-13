import os
import asyncio
import discord
from discord import app_commands
from aiohttp import web
from google import genai
from google.genai import types

DISCORD_TOKEN = (os.getenv("DISCORD_TOKEN") or "").strip()
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()

gemini_client = genai.Client(api_key=GEMINI_API_KEY)

intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)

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

# 1. 訊息右鍵「應用程式」選單指令（對訊息按右鍵 -> 應用程式 -> 叫屁眼解釋這則訊息）
@tree.context_menu(name="叫屁眼解釋這則訊息")
@app_commands.allowed_installs(guilds=True, users=True)
@app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
async def context_explain(interaction: discord.Interaction, message: discord.Message):
    if not message.content:
        await interaction.response.send_message("這則訊息沒有文字內容喔！", ephemeral=True)
        return
    await interaction.response.defer()
    prompt = f"請幫我白話解釋、翻譯或回覆以下這段 Discord 訊息內容：\n\n「{message.content}」"
    reply_text = await ask_gemini(prompt)
    if len(reply_text) <= 1900:
        await interaction.followup.send(reply_text)
    else:
        await interaction.followup.send(reply_text[:1900])
        for i in range(1900, len(reply_text), 1900):
            await interaction.followup.send(reply_text[i:i+1900])

# 2. 斜線指令（輸入 /問 直接發問）
@tree.command(name="問", description="直接向屁眼發問（支援任何伺服器與私訊）")
@app_commands.describe(內容="你想問的問題或指令")
@app_commands.allowed_installs(guilds=True, users=True)
@app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
async def slash_ask(interaction: discord.Interaction, 內容: str):
    await interaction.response.defer()
    reply_text = await ask_gemini(內容)
    if len(reply_text) <= 1900:
        await interaction.followup.send(reply_text)
    else:
        await interaction.followup.send(reply_text[:1900])
        for i in range(1900, len(reply_text), 1900):
            await interaction.followup.send(reply_text[i:i+1900])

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
    await tree.sync()
    print(f"✅ 應用程式與右鍵選單指令已成功上線：{client.user}")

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
