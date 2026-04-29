import discord
import requests
import json
from bs4 import BeautifulSoup
from discord.ext import commands, tasks
from datetime import datetime

# Load config
with open("config.json") as f:
    config = json.load(f)

TOKEN = config["token"]
CHANNEL_ID = config["channel_id"]
AREAS = config["areas"]
ALERT_ROLE = config["alert_role"]

BASE_URL = "https://civilprotection.gov.gr/arxeio-imerision-xartwn"

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)


def get_latest():
    r = requests.get(BASE_URL)
    soup = BeautifulSoup(r.text, "html.parser")

    article = soup.find("a", href=True)
    map_page = "https://civilprotection.gov.gr" + article["href"]

    r2 = requests.get(map_page)
    soup2 = BeautifulSoup(r2.text, "html.parser")

    text = soup2.get_text()

    # Risk detection
    risk = 0
    if "Κατηγορία Κινδύνου 5" in text:
        risk = 5
    elif "Κατηγορία Κινδύνου 4" in text:
        risk = 4
    elif "Κατηγορία Κινδύνου 3" in text:
        risk = 3

    # Area detection
    found_areas = [a for a in AREAS if a in text]

    # Image
    img = soup2.find("img")
    img_url = img["src"]

    return risk, found_areas, img_url, map_page


def already_sent(url):
    try:
        with open("last_map.txt", "r") as f:
            return f.read() == url
    except:
        return False


def save_last(url):
    with open("last_map.txt", "w") as f:
        f.write(url)


async def send_alert(channel, risk, areas, img_url, page_url, force=False):
    if already_sent(page_url) and not force:
        return

    img_data = requests.get(img_url).content
    with open("map.png", "wb") as f:
        f.write(img_data)

    if risk >= 4 and areas:
        await channel.send(
            f"{ALERT_ROLE} 🚨 **ΕΚΤΑΚΤΗ ΕΙΔΟΠΟΙΗΣΗ** 🚨\n"
            f"🔥 Κίνδυνος πυρκαγιάς: {risk}\n"
            f"📍 Περιοχές: {', '.join(areas)}\n"
            f"🔗 {page_url}",
            file=discord.File("map.png")
        )
    else:
        print("No alert σήμερα")

    save_last(page_url)


# ⏰ Τρέχει κάθε 1 ώρα (όχι 24h για να μη χάσεις update)
@tasks.loop(hours=1)
async def check():
    channel = bot.get_channel(CHANNEL_ID)
    risk, areas, img_url, page_url = get_latest()
    await send_alert(channel, risk, areas, img_url, page_url)


# COMMANDS

@bot.command()
async def now(ctx):
    risk, areas, img_url, page_url = get_latest()
    await send_alert(ctx.channel, risk, areas, img_url, page_url, force=True)


@bot.command()
async def test(ctx):
    await ctx.send("🚨 TEST ALERT 🚨")


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    check.start()


bot.run(TOKEN)