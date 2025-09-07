# Projeto: Selo de Prometeu

O Selo de Prometeu é uma API que transforma informações de produtos em etiquetas artísticas e informativas, geradas por IA e prontas para impressão em impressoras térmicas.

---

### Status do Projeto e Entendimentos Atuais

Esta seção serve como um resumo do estado atual do projeto e das decisões de arquitetura.

1.  **Arquitetura Desacoplada (Confirmado):**
    *   **Selo de Prometeu (Esta Aplicação):** Atua como um orquestrador e cliente HTTP. Suas responsabilidades são: receber requisições, chamar o agente de IA, e por fim, gerar a imagem da etiqueta e os comandos de impressão (ZPL).
    *   **ADK Agent Server (Serviço Externo):** É um programa separado e independente. Sua única responsabilidade é ser um especialista em se comunicar com a IA (Gemini) para gerar conteúdo (schemas e atributos) quando solicitado.

2.  **Fluxo de Geração (Confirmado):**
    *   Uma requisição chega à API "Selo de Prometeu".
    *   A API chama o "ADK Agent Server" para obter o schema da categoria do produto.
    *   A API chama o "ADK Agent Server" novamente para obter os atributos do produto, usando o schema como guia.
    *   A API usa o serviço interno `label_service` para desenhar a imagem da etiqueta.
    *   A imagem é convertida para ZPL e retornada na resposta.

3.  **Persistência de Schemas (Novo!):**
    *   Para otimizar e reduzir custos, schemas de categoria serão gerados pela IA **apenas uma vez**.
    *   Após a primeira geração, o schema será salvo localmente (ex: em `data/schemas/[nome_da_categoria].json`).
    *   Para requisições futuras da mesma categoria, o schema local será utilizado, evitando uma nova chamada à IA.

---

### Tech Stack

*   **Backend:** Python 3.10+, FastAPI
*   **Comunicação com Agente:** HTTP (via `httpx`)
*   **Processamento de Imagem:** Pillow
*   **Geração ZPL:** zplgrf
*   **Impressora Alvo:** Elgin L42 PRO Full (300 DPI)

### Desenvolvimento

O desenvolvimento é guiado por testes (TDD) e segue as diretrizes do `GEMINI.md`.

1.  **Configurar Ambiente:**
    ```bash
    python -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    ```

2.  **Configurar Variáveis:**
    *   Crie um arquivo `.env`.
    *   Adicione a URL do seu ADK Agent Server:
        ```
        ADK_AGENT_URL="http://localhost:8000/chat"
        ```

3.  **Rodar Testes:**
    ```bash
    pytest
    ```