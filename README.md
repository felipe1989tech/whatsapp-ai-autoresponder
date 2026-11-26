# 🤖 WhatsApp AI Autoresponder

> Atendimento automático no WhatsApp Web com Python, Selenium e OpenAI — respostas prontas, catálogo de produtos via SQLite e IA para o resto.
> Automated WhatsApp Web customer service with Python, Selenium and OpenAI.

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![Selenium](https://img.shields.io/badge/Selenium-4-43B02A?logo=selenium&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-API-412991?logo=openai&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)

---

## 🇧🇷 Português

### Sobre
Bot que roda no seu computador, abre o **WhatsApp Web** no Chrome e responde automaticamente às conversas individuais. Mensagens simples (saudações, agradecimentos, pedido de produtos) recebem respostas prontas; as demais são respondidas pela **API da OpenAI**, com histórico separado por contato.

### Funcionalidades
- Login pelo QR Code com espera automática.
- Varredura contínua da lista de conversas.
- Respostas prontas para: "oi/olá", "bom dia", "boa tarde", "boa noite", "tudo bem", "obrigado/obrigada".
- Lista de produtos e preços lida de um banco **SQLite** quando o contato envia "produtos".
- Respostas com IA (modelo configurável, padrão `gpt-4o-mini`) com histórico **por contato**.
- Ignora conversas de grupo.
- Travas para não responder duas vezes à mesma mensagem nem às próprias respostas do bot.
- Log com data/hora no console e no arquivo `bot.log`.
- Configuração por arquivo `.env` (nenhuma chave no código).

### Tecnologias
Python · Selenium · webdriver-manager · OpenAI API · SQLite · python-dotenv

### Pré-requisitos
- Python 3.9 ou superior
- Google Chrome instalado
- Conta no WhatsApp com acesso ao WhatsApp Web
- Chave da API da OpenAI

### Instalação
```bash
git clone https://github.com/felipe1989tech/whatsapp-ai-autoresponder.git
cd whatsapp-ai-autoresponder
python -m venv venv
# Windows: venv\Scripts\activate | Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # no Windows: copy .env.example .env
```
Edite o `.env` e preencha `OPENAI_API_KEY`.

Banco de produtos (opcional) — crie o `database.db` com a tabela esperada:
```sql
CREATE TABLE produtos (nome TEXT NOT NULL, preco REAL NOT NULL);
INSERT INTO produtos (nome, preco) VALUES ('Produto exemplo', 19.90);
```

### Como usar
```bash
python main.py
```
1. O Chrome abre no WhatsApp Web.
2. Escaneie o QR Code com o celular.
3. O bot começa a responder. Para encerrar, pressione `Ctrl + C`.

Variáveis do `.env`:

| Variável | Padrão | Descrição |
|---|---|---|
| `OPENAI_API_KEY` | — | Chave da API da OpenAI |
| `OPENAI_MODEL` | `gpt-4o-mini` | Modelo usado nas respostas |
| `DB_PATH` | `database.db` | Caminho do banco SQLite |
| `LOG_FILE` | `bot.log` | Arquivo de log |
| `LOGIN_TIMEOUT` | `300` | Segundos de espera pelo QR Code |
| `SCAN_INTERVAL` | `5` | Segundos entre cada varredura |
| `MAX_HISTORY` | `20` | Mensagens guardadas por contato para a IA |

### Estrutura do projeto
```
whatsapp-ai-autoresponder/
├── main.py           # Código do bot
├── requirements.txt  # Dependências
├── .env.example      # Modelo de configuração
├── .gitignore
├── LICENSE
└── README.md
```

---

## 🇺🇸 English

### About
A bot that runs on your own computer, opens **WhatsApp Web** in Chrome and automatically replies to one-to-one chats. Simple messages (greetings, thanks, product requests) get canned replies; everything else is answered by the **OpenAI API**, with a separate history per contact.

### Features
- QR Code login with automatic wait.
- Continuous scan of the chat list.
- Canned replies for Portuguese greetings ("oi/olá", "bom dia", "boa tarde", "boa noite", "tudo bem") and thanks ("obrigado/obrigada").
- Product and price list read from a **SQLite** database when the contact sends "produtos".
- AI replies (configurable model, default `gpt-4o-mini`) with **per-contact** history.
- Ignores group chats.
- Guards against answering the same message twice or replying to the bot's own messages.
- Timestamped logging to console and `bot.log`.
- `.env`-based configuration (no keys in the code).

### Tech stack
Python · Selenium · webdriver-manager · OpenAI API · SQLite · python-dotenv

### Prerequisites
- Python 3.9+
- Google Chrome
- A WhatsApp account with WhatsApp Web access
- An OpenAI API key

### Installation
```bash
git clone https://github.com/felipe1989tech/whatsapp-ai-autoresponder.git
cd whatsapp-ai-autoresponder
python -m venv venv
# Windows: venv\Scripts\activate | Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # on Windows: copy .env.example .env
```
Edit `.env` and set `OPENAI_API_KEY`.

Product database (optional) — create `database.db` with the expected table:
```sql
CREATE TABLE produtos (nome TEXT NOT NULL, preco REAL NOT NULL);
INSERT INTO produtos (nome, preco) VALUES ('Sample product', 19.90);
```

### Usage
```bash
python main.py
```
1. Chrome opens WhatsApp Web.
2. Scan the QR Code with your phone.
3. The bot starts replying. Press `Ctrl + C` to stop.

See the environment variables table in the Portuguese section above.

### Project structure
```
whatsapp-ai-autoresponder/
├── main.py           # Bot source code
├── requirements.txt  # Dependencies
├── .env.example      # Configuration template
├── .gitignore
├── LICENSE
└── README.md
```

---

## ⚠️ Aviso / Disclaimer
🇧🇷 Este projeto automatiza o WhatsApp Web e não usa a API oficial da Meta. O uso de automações pode violar os Termos de Serviço do WhatsApp e resultar em bloqueio do número. Use com responsabilidade, sem disparos em massa e apenas com contatos que aceitaram ser atendidos. Os seletores da página podem mudar com atualizações do WhatsApp.

🇺🇸 This project automates WhatsApp Web and does not use Meta's official API. Automation may violate WhatsApp's Terms of Service and lead to account bans. Use responsibly, never for bulk messaging, and only with contacts who agreed to be served. Page selectors may break when WhatsApp updates its UI.

## 👤 Autor / Author
**Felipe Pinheiro — ByteCerto**
GitHub: [@felipe1989tech](https://github.com/felipe1989tech)

Licença MIT — veja [LICENSE](LICENSE). / MIT License — see [LICENSE](LICENSE).
