"""Discord bot de venda automatica para loja de proxies e contas.
Python 3.11+ com discord.py 2.x
"""
import io
import json
import os
import re
import secrets
import uuid

import discord
from discord import app_commands, ui, Embed, File
from PIL import Image, ImageDraw, ImageFont
import qrcode
import pytesseract

from pydantic import BaseModel, Field
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Configuracao
# ---------------------------------------------------------------------------

load_dotenv()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = discord.Bot intents=intents

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "products.json")

PIX_NAME = os.getenv("PIX_NAME", "")
PIX_KEY = os.getenv("PIX_KEY", "")
SALES_CHANNEL_ID = int(os.getenv("SALES_CHANNEL_ID", "0"))
TICKET_CHANNEL_ID = int(os.getenv("TICKET_CHANNEL_ID", "0"))

# ---------------------------------------------------------------------------
# Modelos
# ---------------------------------------------------------------------------

class ProductConfig(BaseModel):
    name: str = Field(..., description="Nome do produto exibido ao cliente")
    value: float = Field(..., description="Preco em reais, ex 5.00")
    description: str = Field(default="", description="Descricao curta")
    video_id: str = Field(default="", description="ID do video de instrucoes")
    image_id: str = Field(default="", description="ID da imagem do produto")

class BotConfig(BaseModel):
    products: dict[str, ProductConfig] = Field(default_factory=dict)
    videos: dict[str, str] = Field(default_factory=dict)  # key -> video_id (discord)

# ---------------------------------------------------------------------------
# Utils
# ---------------------------------------------------------------------------

def load_config() -> BotConfig:
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return BotConfig(**raw)
    return BotConfig()

def save_config(cfg: BotConfig):
    data = cfg.model_dump(mode="json")
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def gen_product_id() -> str:
    return uuid.uuid4().hex[:8]

def gen_ticket_code() -> str:
    return f"#{secrets.randbelow(100000):05d}"

def generate_pix_qr(value: float, key: str) -> Image.Image:
    # Gera QR pix estatico com o valor e a chave PIX
    data = f"00020126{len(key)+2:02d}0112BR.GOV.BCB.PIX01{len(key):02d}{key}5204000053039865802BR59{len(PIX_NAME):02d}{PIX_NAME}6009SAO PAULO"
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    img = img.resize((300, 300))
    return img

def extract_pix_data(text: str) -> dict:
    """Tenta extrair valor e informacoes do comprovante via OCR."""
    value_match = re.search(r"([0-9]{1,3}(?:[.,][0-9]{2}))", text)
    name_match = re.search(r"[Nn]ome[.:]+[ \t]*(.+?)[\n\r]", text)
    pix_match = re.search(r"([A-Za-z0-9+_.-]+@{0,1}[A-Za-z0-9.-]*)", text)
    return {
        "value": value_match.group(1) if value_match else None,
        "pix_key": pix_match.group(1) if pix_match else None,
        "name": name_match.group(1).strip() if name_match else None,
    }

# ---------------------------------------------------------------------------
# Classes de UI
# ---------------------------------------------------------------------------

class ConfirmButtonsView(ui.View):
    def __init__(self, owner: discord.Member):
        super().__init__()
        self.owner = owner

    @ui.button(label="Adquirir produto", style=discord.ButtonStyle.green, emoji="✅")
    async def confirm(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user != self.owner:
            return await interaction.response.send_message("So o dono do ticket pode confirmar.", ephemeral=True)
        await interaction.response.send_message("Pagamento requisitado. Envie o comprovante.", ephemeral=True)

class SupportChoiceView(ui.View):
    def __init__(self, owner: discord.Member):
        super().__init__()
        self.owner = owner

    @ui.button(label="Suporte", style=discord.ButtonStyle.blurple, emoji="\U0001F6E0️")
    async def support(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user != self.owner:
            return await interaction.response.send_message("So o dono do ticket pode escolher.", ephemeral=True)
        await interaction.response.send_message("Ticket de suporte aberto. Descreva seu problema.", ephemeral=True)

    @ui.button(label="Trocar produto", style=discord.ButtonStyle.red, emoji="\U0001F504")
    async def exchange(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user != self.owner:
            return await interaction.response.send_message("So o dono do ticket pode escolher.", ephemeral=True)
        await interaction.response.send_message("Pedido de troca registrado. Qual produto deseja trocar?", ephemeral=True)

# ---------------------------------------------------------------------------
# Comandos
# ---------------------------------------------------------------------------

# -- Vendas --

@app_commands.command(name="proxy-android", description="Abrir ticket de venda de proxy Android")
async def proxy_android(interaction: discord.Interaction):
    channel = interaction.channel or interaction.user
    await interaction.response.send_message("Abrindo ticket de venda de proxy Android...", ephemeral=True)
    ticket_code = gen_ticket_code()
    product_id = "proxy-android"
    cfg = load_config()
    product = cfg.products.get(product_id)
    if not product:
        return await interaction.followup.send("Produto proxy-android nao configurado. Use /confi-bot.", ephemeral=True)
    value = product.value
    value_str = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if not PIX_KEY:
        return await interaction.followup.send("Chave PIX nao configurada. Use /confi-bot.", ephemeral=True)
    qr_img = generate_pix_qr(value, PIX_KEY)
    qr_bytes = io.BytesIO()
    qr_img.save(qr_bytes, format="PNG")
    qr_bytes.seek(0)
    embed = Embed(title=f"Ticket {ticket_code}", description=f"Produto: {product.name}\nValor: R$ {value_str}\nEscaneie o QR code abaixo para pagar via PIX.", color=discord.Color.green())
    await interaction.followup.send(embed=embed, file=File(qr_bytes, "pix_qr.png"), view=ConfirmButtonsView(interaction.user))

@app_commands.command(name="proxy-ios", description="Abrir ticket de venda de proxy iOS")
async def proxy_ios(interaction: discord.Interaction):
    channel = interaction.channel or interaction.user
    await interaction.response.send_message("Abrindo ticket de venda de proxy iOS...", ephemeral=True)
    ticket_code = gen_ticket_code()
    product_id = "proxy-ios"
    cfg = load_config()
    product = cfg.products.get(product_id)
    if not product:
        return await interaction.followup.send("Produto proxy-ios nao configurado. Use /confi-bot.", ephemeral=True)
    value = product.value
    value_str = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if not PIX_KEY:
        return await interaction.followup.send("Chave PIX nao configurada. Use /confi-bot.", ephemeral=True)
    qr_img = generate_pix_qr(value, PIX_KEY)
    qr_bytes = io.BytesIO()
    qr_img.save(qr_bytes, format="PNG")
    qr_bytes.seek(0)
    embed = Embed(title=f"Ticket {ticket_code}", description=f"Produto: {product.name}\nValor: R$ {value_str}\nEscaneie o QR code abaixo para pagar via PIX.", color=discord.Color.green())
    await interaction.followup.send(embed=embed, file=File(qr_bytes, "pix_qr.png"), view=ConfirmButtonsView(interaction.user))

@app_commands.command(name="contas-free-fire", description="Abrir ticket de venda de contas Free Fire")
async def contas_free_fire(interaction: discord.Interaction):
    await interaction.response.send_message("Abrindo ticket de venda de contas Free Fire...", ephemeral=True)
    ticket_code = gen_ticket_code()
    product_id = "contas-free-fire"
    cfg = load_config()
    product = cfg.products.get(product_id)
    if not product:
        return await interaction.followup.send("Produto contas-free-fire nao configurado. Use /confi-bot.", ephemeral=True)
    value = product.value
    value_str = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if not PIX_KEY:
        return await interaction.followup.send("Chave PIX nao configurada. Use /confi-bot.", ephemeral=True)
    qr_img = generate_pix_qr(value, PIX_KEY)
    qr_bytes = io.BytesIO()
    qr_img.save(qr_bytes, format="PNG")
    qr_bytes.seek(0)
    embed = Embed(title=f"Ticket {ticket_code}", description=f"Produto: {product.name}\nValor: R$ {value_str}\nEscaneie o QR code abaixo para pagar via PIX.", color=discord.Color.green())
    await interaction.followup.send(embed=embed, file=File(qr_bytes, "pix_qr.png"), view=ConfirmButtonsView(interaction.user))

# -- Configuracao de produtos --

@app_commands.command(name="confi-bot", description="Abrir painel de configuracao dos produtos")
async def confi_bot(interaction: discord.Interaction):
    if interaction.user.id != interaction.guild.owner.id and not interaction.user.guild_permissions.administrator:
        return await interaction.response.send_message("Apenas o dono do servidor ou admins podem acessar.", ephemeral=True)
    cfg = load_config()
    embed = Embed(title="Painel de Configuracao", description="Escolha o que configurar abaixo.", color=discord.Color.blue())
    view = ui.View()
    for pid, product in cfg.products.items():
        value_str = f"{product.value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        embed.add_field(name=product.name, value=f"Valor: R$ {value_str}\nID: {pid}", inline=False)
    await interaction.response.send_message(embed=embed, view=view)

# -- Anuncio --

@app_commands.command(name="anunciar", description="Enviar anuncio para o servidor")
async def anunciar(interaction: discord.Interaction, mensagem: str):
    if interaction.user.id != interaction.guild.owner.id and not interaction.user.guild_permissions.administrator:
        return await interaction.response.send_message("Apenas o dono do servidor ou admins podem enviar anuncios.", ephemeral=True)
    embed = Embed(title="Anuncio", description=mensagem, color=discord.Color.gold())
    await interaction.response.send_message(embed=embed)

# -- Videos --

@app_commands.command(name="video-android", description="Associar video de instrucoes para proxy Android")
async def video_android(interaction: discord.Interaction, video_url: str = None):
    if interaction.user.id != interaction.guild.owner.id and not interaction.user.guild_permissions.administrator:
        return await interaction.response.send_message("Apenas o dono do servidor ou admins podem configurar videos.", ephemeral=True)
    cfg = load_config()
    cfg.videos["android"] = video_url or ""
    save_config(cfg)
    await interaction.response.send_message("Video para proxy Android configurado.", ephemeral=True)

@app_commands.command(name="video-ios", description="Associar video de instrucoes para proxy iOS")
async def video_ios(interaction: discord.Interaction, video_url: str = None):
    if interaction.user.id != interaction.guild.owner.id and not interaction.user.guild_permissions.administrator:
        return await interaction.response.send_message("Apenas o dono do servidor ou admins podem configurar videos.", ephemeral=True)
    cfg = load_config()
    cfg.videos["ios"] = video_url or ""
    save_config(cfg)
    await interaction.response.send_message("Video para proxy iOS configurado.", ephemeral=True)

# -- Ticket de suporte --

@app_commands.command(name="ticket", description="Abrir ticket de suporte ou troca")
async def ticket(interaction: discord.Interaction):
    await interaction.response.send_message("Escolha o tipo de ticket abaixo:", view=SupportChoiceView(interaction.user))

# ---------------------------------------------------------------------------
# Hooks
# ---------------------------------------------------------------------------

@bot.event
async def on_ready():
    print(f"Bot logado como {bot.user} (ID: {bot.user.id})")
    await bot.tree.sync()

@bot.event
async def on_message(message: discord.Message):
    # Verifica comprovantes enviados em canais de ticket
    if message.channel.type == discord.ChannelType.text and message.author != bot.user:
        if "comprovante" in message.content.lower() or message.attachments:
            attachments = message.attachments
            if attachments:
                for att in attachments:
                    if att.content_type and att.content_type.startswith("image"):
                        img_data = await att.read()
                        pil_img = Image.open(io.BytesIO(img_data))
                        text = pytesseract.image_to_string(pil_img)
                        pix_data = extract_pix_data(text)
                        if pix_data["value"]:
                            await message.channel.send(f"Comprovante lido. Valor detectado: {pix_data['value']}. Aguardando confirmacao.", ephemeral=True)
                        else:
                            await message.channel.send("Nao consegui ler o valor do comprovante. Verifique e envie novamente.", ephemeral=True)
    # Ignora mensagens proprias para evitar loop
    if message.author == bot.user:
        return

# ---------------------------------------------------------------------------
# Inicio
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    bot.run(os.getenv("DISCORD_TOKEN"))