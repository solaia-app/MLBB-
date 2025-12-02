import os
from keep_alive import keep_alive
import discord
from discord import app_commands
from discord.ext import commands, tasks
import sqlite3
import random
import datetime
import asyncio

# ==============================================================================
# 🔒 SECURE TOKEN SETUP
# ==============================================================================
# Looks for the token in Render Settings
BOT_TOKEN = os.getenv("DISCORD_TOKEN") 

# ==============================================================================
# DATABASE
# ==============================================================================
conn = sqlite3.connect("solbot_data.db")
cursor = conn.cursor()

def initialize_db():
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER, guild_id INTEGER, xp INTEGER DEFAULT 0,
            level INTEGER DEFAULT 1, balance INTEGER DEFAULT 0, last_daily TEXT,
            PRIMARY KEY (user_id, guild_id)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS server_config (
            guild_id INTEGER PRIMARY KEY, log_channel_id INTEGER
        )
    """)
    conn.commit()

initialize_db()

class SolBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="s!", intents=discord.Intents.all())

    async def setup_hook(self):
        self.add_view(TicketLauncher()) 
        await self.tree.sync()
        print("☀️ SolBot is Online!")

bot = SolBot()

# ==============================================================================
# COMMANDS
# ==============================================================================
@tasks.loop(seconds=60)
async def change_status():
    await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.watching, name="Premium Servers"))

@bot.tree.command(name="profile", description="View profile")
async def profile(interaction: discord.Interaction, member: discord.Member = None):
    await interaction.response.defer()
    target = member or interaction.user
    cursor.execute("SELECT xp, level, balance FROM users WHERE user_id = ? AND guild_id = ?", (target.id, interaction.guild.id))
    result = cursor.fetchone() or (0, 1, 0)
    embed = discord.Embed(title=f"👤 {target.name}", color=0xFFD700)
    embed.add_field(name="Balance", value=f"${result[2]}")
    embed.add_field(name="Level", value=f"{result[1]}")
    embed.set_thumbnail(url=target.avatar.url if target.avatar else target.default_avatar.url)
    await interaction.followup.send(embed=embed)

@bot.tree.command(name="setup_logs", description="Admin Only: Logs")
@app_commands.checks.has_permissions(administrator=True)
async def setup_logs(interaction: discord.Interaction, channel: discord.TextChannel):
    cursor.execute("INSERT OR REPLACE INTO server_config VALUES (?, ?)", (interaction.guild.id, channel.id))
    conn.commit()
    await interaction.response.send_message(f"✅ Logs set to {channel.mention}")

@bot.event
async def on_message_delete(message):
    if message.author.bot: return
    cursor.execute("SELECT log_channel_id FROM server_config WHERE guild_id = ?", (message.guild.id,))
    res = cursor.fetchone()
    if res and (ch := bot.get_channel(res[0])):
        await ch.send(embed=discord.Embed(title="🗑️ Deleted", description=f"**{message.author}**: {message.content}", color=0xFF4500))

class TicketLauncher(discord.ui.View):
    def __init__(self): super().__init__(timeout=None)
    @discord.ui.button(label="Support Ticket", style=discord.ButtonStyle.blurple, custom_id="ticket_btn")
    async def ticket(self, i, b):
        c = await i.guild.create_text_channel(f"ticket-{i.user.name}", overwrites={i.guild.default_role: discord.PermissionOverwrite(read_messages=False), i.user: discord.PermissionOverwrite(read_messages=True)})
        await c.send(f"{i.user.mention} Staff is coming!", view=CloseTicket())
        await i.response.send_message("Ticket Opened!", ephemeral=True)

class CloseTicket(discord.ui.View):
    def __init__(self): super().__init__(timeout=None)
    @discord.ui.button(label="Close", style=discord.ButtonStyle.red)
    async def close(self, i, b):
        await i.response.send_message("Closing...")
        await asyncio.sleep(2)
        await i.channel.delete()

@bot.tree.command(name="setup_tickets", description="Admin Only: Ticket Panel")
@app_commands.checks.has_permissions(administrator=True)
async def setup_tickets(interaction: discord.Interaction):
    await interaction.channel.send(embed=discord.Embed(title="Support", color=0xFFD700), view=TicketLauncher())
    await interaction.response.send_message("Done", ephemeral=True)

# ==============================================================================
# START
# ==============================================================================
if __name__ == "__main__":
    keep_alive()
    if BOT_TOKEN:
        bot.run(BOT_TOKEN)
    else:
        print("❌ Token not found! Add DISCORD_TOKEN to Environment Variables.")