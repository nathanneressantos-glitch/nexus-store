# Bot de Venda Automatica para Discord

Bot para loja de proxies e contas Free Fire com pagamentos via PIX e leitura de comprovantes.

## Instalaçao

```powershell
pip install -r requirements.txt
```

## Configuraçao

1. Copie `.env.example` para `.env` e preencha:
   - `DISCORD_TOKEN`
   - `SALES_CHANNEL_ID`
   - `TICKET_CHANNEL_ID`
   - `PIX_KEY`
   - `PIX_NAME`

2. Configure os produtos e videos em `products.json`

## Comandos

- `/proxy-android` - Ticket de venda de proxy Android
- `/proxy-ios` - Ticket de venda de proxy iOS
- `/contas-free-fire` - Ticket de venda de contas Free Fire
- `/confi-bot` - Painel de configuracao dos produtos
- `/anunciar` - Enviar anuncio para o servidor
- `/video-android` / `/video-ios` - Configurar videos de instrucoes
- `/ticket` - Abrir ticket de suporte ou troca

## Iniciando o bot

```powershell
python bot.py
```

## Observacoes

- O bot precisa dos permissoes adequadas no servidor
- A leitura de comprovantes funciona com imagens claras do PIX
- O QR code gerado e estatico e depende do cliente pagar corretamente