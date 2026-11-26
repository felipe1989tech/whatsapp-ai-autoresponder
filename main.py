"""
WhatsApp AI Autoresponder
=========================

Bot de atendimento automático para o WhatsApp Web.

O bot abre o WhatsApp Web no Chrome (via Selenium), percorre a lista de
conversas, lê a última mensagem de cada contato e responde:

- com respostas prontas para saudações e agradecimentos;
- com a lista de produtos do banco SQLite quando o contato pede "produtos";
- com a API da OpenAI (modelo configurável) para todo o resto.

Conversas de grupo são ignoradas e há travas para não responder duas vezes
à mesma mensagem nem responder às próprias mensagens do bot.

Autor: Felipe Pinheiro — ByteCerto
"""

import logging
import os
import re
import sqlite3
import time
import unicodedata

from dotenv import load_dotenv
from openai import OpenAI
from selenium import webdriver
from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

# ---------------------------------------------------------------------------
# Configuração (lida do arquivo .env — nunca coloque chaves direto no código)
# ---------------------------------------------------------------------------
load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
DB_PATH = os.getenv("DB_PATH", "database.db")
LOG_FILE = os.getenv("LOG_FILE", "bot.log")

# Tempo máximo (s) para esperar o login pelo QR Code
TEMPO_LOGIN = int(os.getenv("LOGIN_TIMEOUT", "300"))
# Intervalo (s) entre uma varredura completa das conversas e a próxima
INTERVALO_VARREDURA = int(os.getenv("SCAN_INTERVAL", "5"))
# Quantidade máxima de mensagens (usuário + bot) guardadas por contato
MAX_HISTORICO = int(os.getenv("MAX_HISTORY", "20"))

# Seletores do WhatsApp Web (podem mudar quando o WhatsApp atualizar a página)
XPATH_LISTA_CONVERSAS = '//*[@id="pane-side"]/div[1]/div/div/div'
XPATH_PAINEL_LATERAL = '//*[@id="pane-side"]'
XPATH_CAIXA_MENSAGEM = '//*[@id="main"]//footer//div[@contenteditable="true"]'
XPATH_MENSAGENS = '//*[@id="main"]//div[@data-testid="msg-container"]'
CSS_SUBTITULO_HEADER = '#main header div[dir="auto"] span'
CSS_POPUP_CONFIRMACAO = '[data-testid="confirm-popup"]'

# ---------------------------------------------------------------------------
# Log: mensagens com data/hora no console e acumuladas no arquivo bot.log,
# para que avisos e erros antigos possam ser consultados depois.
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%d/%m/%Y %H:%M:%S",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
    ],
)
log = logging.getLogger("whatsapp-bot")

# ---------------------------------------------------------------------------
# Estado do bot (em memória)
# ---------------------------------------------------------------------------
mensagens_respondidas: dict[str, str] = {}  # contato -> última mensagem já respondida
ultima_resposta_bot: dict[str, str] = {}  # contato -> última resposta enviada pelo bot
historicos: dict[str, list[dict]] = {}  # contato -> histórico da conversa com a IA

PROMPT_SISTEMA = """Você é um assistente virtual de inteligência artificial que atende pessoas pelo WhatsApp. A conversa atual é com *{contato}*.

Diretrizes:
- Responda de forma educada, clara, objetiva e profissional.
- Chame a pessoa pelo nome quando for natural.
- Seja útil e, se não souber a resposta, diga isso com honestidade.
- Não solicite nem compartilhe dados pessoais ou sensíveis.
- Mantenha respostas curtas, adequadas a uma conversa de WhatsApp, e evite emojis.
"""

# Cliente da OpenAI (criado só se a chave existir)
cliente_openai = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None


# ---------------------------------------------------------------------------
# Funções auxiliares
# ---------------------------------------------------------------------------
def normalizar(texto: str) -> str:
    """Deixa o texto em minúsculas e sem acentos (ex.: 'Olá' -> 'ola')."""
    sem_acento = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return sem_acento.lower().strip()


def contem_palavra(texto: str, *termos: str) -> bool:
    """
    Verifica se algum dos termos aparece no texto como palavra inteira.

    Evita falsos positivos como 'oi' dentro de 'noite' ou 'foi'.
    """
    return any(re.search(rf"\b{re.escape(termo)}\b", texto) for termo in termos)


def limpar_texto_mensagem(texto: str) -> str:
    """Remove a linha de horário (ex.: '10:23') que vem colada no final do texto da mensagem."""
    linhas = texto.split("\n")
    if linhas and re.match(r"^\d{1,2}:\d{2}$", linhas[-1].strip()):
        linhas = linhas[:-1]
    return "\n".join(linhas).strip()


# ---------------------------------------------------------------------------
# Selenium / WhatsApp Web
# ---------------------------------------------------------------------------
def iniciar_navegador() -> WebDriver:
    """Abre o Chrome e carrega o WhatsApp Web."""
    opcoes = Options()
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=opcoes)
    driver.get("https://web.whatsapp.com/")
    return driver


def espera_login(driver: WebDriver) -> None:
    """Aguarda (espera explícita) até o WhatsApp Web carregar após a leitura do QR Code."""
    log.info("Aguardando o escaneamento do QR Code (até %s s)...", TEMPO_LOGIN)
    WebDriverWait(driver, TEMPO_LOGIN, poll_frequency=2).until(
        EC.presence_of_element_located((By.XPATH, XPATH_PAINEL_LATERAL))
    )
    log.info("Login detectado! O WhatsApp Web está pronto.")


def enviar_mensagem(driver: WebDriver, contato: str, mensagem: str) -> bool:
    """
    Envia uma mensagem no chat que está aberto.

    Faz até 2 tentativas (o WhatsApp recria elementos com frequência).
    Retorna True se a mensagem foi enviada.
    """
    for tentativa in range(1, 3):
        try:
            caixa = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, XPATH_CAIXA_MENSAGEM))
            )
            caixa.click()
            caixa.send_keys(mensagem)
            caixa.send_keys(Keys.ENTER)
            log.info("Mensagem enviada para %s: %s", contato, mensagem)
            return True
        except StaleElementReferenceException:
            log.warning("Tentativa %s falhou ao enviar para %s (elemento recriado). Tentando novamente...",
                        tentativa, contato)
        except Exception as erro:  # noqa: BLE001 — registra qualquer falha do Selenium
            log.warning("Tentativa %s falhou ao enviar para %s. Erro: %s", tentativa, contato, erro)
        time.sleep(2)

    log.error("Não foi possível enviar a mensagem para %s.", contato)
    return False


def fechar_popup_se_existir(driver: WebDriver) -> None:
    """Fecha popups de confirmação que bloqueiam cliques."""
    try:
        if driver.find_elements(By.CSS_SELECTOR, CSS_POPUP_CONFIRMACAO):
            log.info("Popup detectado, tentando fechar...")
            driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            time.sleep(1)
    except Exception as erro:  # noqa: BLE001
        log.warning("Erro ao fechar popup: %s", erro)


def eh_grupo(driver: WebDriver) -> bool:
    """Identifica conversa de grupo pelo subtítulo do cabeçalho (lista de participantes)."""
    subtitulo = driver.find_elements(By.CSS_SELECTOR, CSS_SUBTITULO_HEADER)
    if len(subtitulo) > 1:
        texto_sub = subtitulo[1].text.lower()
        return "," in texto_sub or "você" in texto_sub or "voce" in texto_sub
    return False


# ---------------------------------------------------------------------------
# Banco de dados
# ---------------------------------------------------------------------------
def buscar_produtos() -> str:
    """Busca os produtos no SQLite e devolve um texto pronto para enviar ao cliente."""
    try:
        with sqlite3.connect(DB_PATH) as conn:
            produtos = conn.execute("SELECT nome, preco FROM produtos").fetchall()
    except sqlite3.Error as erro:
        log.error("Erro ao consultar produtos em %s: %s", DB_PATH, erro)
        return "Não consegui consultar os produtos agora. Tente novamente em instantes."

    if not produtos:
        return "Nosso estoque está vazio no momento."

    linhas = [f"- {nome}: R${preco:.2f}" for nome, preco in produtos]
    return "Aqui estão nossos produtos:\n" + "\n".join(linhas)


# ---------------------------------------------------------------------------
# Inteligência artificial
# ---------------------------------------------------------------------------
def responder_com_ia(ultima_mensagem: str, contato: str) -> str:
    """
    Gera uma resposta com a OpenAI mantendo um histórico SEPARADO por contato
    (assim a conversa de um cliente não se mistura com a de outro).
    """
    if cliente_openai is None:
        log.error("OPENAI_API_KEY não configurada no .env.")
        return "Desculpe, ocorreu um erro ao processar sua mensagem."

    log.info("Gerando resposta com IA para %s: %s", contato, ultima_mensagem)
    historico = historicos.setdefault(contato, [])
    historico.append({"role": "user", "content": ultima_mensagem})
    # Mantém só as mensagens mais recentes para controlar custo e tamanho
    del historico[:-MAX_HISTORICO]

    mensagens = [{"role": "system", "content": PROMPT_SISTEMA.format(contato=contato)}] + historico

    try:
        resposta = cliente_openai.chat.completions.create(
            model=OPENAI_MODEL,
            messages=mensagens,
            timeout=30,
        )
        texto = (resposta.choices[0].message.content or "").strip()
        texto = " ".join(texto.split("\n"))  # no WhatsApp, ENTER enviaria a mensagem pela metade
        historico.append({"role": "assistant", "content": texto})
        return texto
    except Exception as erro:  # noqa: BLE001
        log.error("Erro ao gerar resposta com IA: %s", erro)
        historico.pop()  # descarta a pergunta que ficou sem resposta
        return "Desculpe, ocorreu um erro ao processar sua mensagem."


def escolher_resposta(mensagem: str, contato: str) -> str:
    """Fluxo de decisão: respostas prontas primeiro; se nada combinar, usa a IA."""
    msg = normalizar(mensagem)

    if contem_palavra(msg, "ola", "oi"):
        return f"Olá {contato}! Como posso ajudar?"
    if "produtos" in msg:
        return buscar_produtos()
    if contem_palavra(msg, "obrigado", "obrigada"):
        return f"De nada {contato}! Estou à disposição."
    if contem_palavra(msg, "bom dia"):
        return f"Bom dia! {contato}, como posso te ajudar?"
    if contem_palavra(msg, "boa tarde"):
        return f"Boa tarde! {contato}, como posso te ajudar?"
    if contem_palavra(msg, "boa noite"):
        return f"Boa noite! {contato}, como posso te ajudar?"
    if contem_palavra(msg, "tudo bem"):
        return f"Tudo ótimo {contato}, como posso te ajudar?"
    return responder_com_ia(mensagem, contato)


# ---------------------------------------------------------------------------
# Loop principal
# ---------------------------------------------------------------------------
def processar_conversa(driver: WebDriver, conversa) -> None:
    """Abre uma conversa da lista lateral e responde a última mensagem, se necessário."""
    fechar_popup_se_existir(driver)

    linhas = [l for l in conversa.text.split("\n") if l.strip() and "não lida" not in l.lower()]
    contato = linhas[0].strip() if linhas else "Cliente"

    conversa.click()
    # Espera explícita: o chat está aberto quando a caixa de mensagem aparece
    WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.XPATH, XPATH_CAIXA_MENSAGEM)))
    fechar_popup_se_existir(driver)
    log.debug("Conversando com: %s", contato)

    if eh_grupo(driver):
        log.debug("Ignorando conversa de grupo: %s", contato)
        return

    mensagens = driver.find_elements(By.XPATH, XPATH_MENSAGENS)
    if not mensagens:
        return

    ultima_mensagem = limpar_texto_mensagem(mensagens[-1].text.strip())
    if not ultima_mensagem:
        return

    # Trava anti-loop: não responde à última mensagem que o próprio bot enviou
    if ultima_resposta_bot.get(contato) == ultima_mensagem:
        return

    # Não responde à mesma mensagem duas vezes
    if mensagens_respondidas.get(contato) == ultima_mensagem:
        return

    log.info("Nova mensagem de %s: %s", contato, ultima_mensagem)
    mensagens_respondidas[contato] = ultima_mensagem

    resposta = escolher_resposta(ultima_mensagem, contato)
    if enviar_mensagem(driver, contato, resposta):
        ultima_resposta_bot[contato] = resposta


def verificar_mensagens(driver: WebDriver) -> None:
    """Percorre as conversas da lista lateral em loop e responde quando necessário."""
    espera_login(driver)
    while True:
        try:
            conversas = driver.find_elements(By.XPATH, XPATH_LISTA_CONVERSAS)
            log.debug("Conversas encontradas: %s", len(conversas))

            for conversa in conversas:
                try:
                    processar_conversa(driver, conversa)
                except StaleElementReferenceException:
                    log.debug("Lista de conversas mudou durante a leitura; seguindo para a próxima.")
                except Exception as erro:  # noqa: BLE001
                    log.warning("Erro ao processar uma conversa: %s", erro)
                    time.sleep(2)
        except Exception as erro:  # noqa: BLE001
            log.error("Erro na verificação de mensagens: %s", erro)

        time.sleep(INTERVALO_VARREDURA)


def main() -> None:
    """Ponto de entrada: abre o navegador e inicia o atendimento automático."""
    if not OPENAI_API_KEY:
        log.warning("OPENAI_API_KEY não encontrada no .env — as respostas com IA ficarão indisponíveis.")
    driver = iniciar_navegador()
    try:
        verificar_mensagens(driver)
    except KeyboardInterrupt:
        log.info("Bot encerrado pelo usuário.")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
