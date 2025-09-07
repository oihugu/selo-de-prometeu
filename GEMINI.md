AGENTS.md: Selo de Prometeu
1. Visão Geral do Projeto
Este documento descreve a arquitetura, as restrições e os objetivos do projeto "Selo de Prometeu". A finalidade é servir como um guia de contexto para agentes de IA que colaboram no desenvolvimento.

Objetivo do Sistema: O projeto consiste na criação de uma API em Python/FastAPI, denominada "Selo de Prometeu", cuja função principal é gerar e preparar para impressão etiquetas de produtos.

Função do Agente: O agente de IA tem como função principal assistir no ciclo de vida do desenvolvimento de software, o que inclui a escrita, refatoração, documentação e teste do código-fonte, operando estritamente dentro das diretrizes e da pilha tecnológica aqui definidas.

2. Pilha Tecnológica (Tech Stack)
O desenvolvimento deve ser contido exclusivamente dentro dos seguintes componentes tecnológicos. Todo o código gerado ou modificado precisa ser compatível com esta pilha.

Linguagem Principal: Python (versão >= 3.10)

Framework da API: FastAPI

Servidor ASGI: Uvicorn

Processamento de Imagem: Pillow (PIL Fork)

Geração de Comandos da Impressora: zplgrf (para conversão de imagens Pillow para o formato ZPL)

Linguagem da Impressora Alvo: ZPL (Zebra Programming Language)

Hardware Alvo: Impressora Elgin L42 PRO Full (300 DPI)

3. Lógica de Negócio e Regras de Geração
Esta seção detalha as regras de negócio para a geração de conteúdo dinâmico.

3.1. Geração e Persistência de Schema por Categoria
Para assegurar a relevância dos atributos e otimizar o uso da API, o sistema implementa um processo de cache na geração de schemas.

Análise de Categoria e Geração de Schema:

Gatilho: Uma requisição para um produto cuja [CATEGORIA] ainda não possui um schema JSON salvo localmente.

Ação:
1. O sistema primeiro verifica um diretório local (ex: `data/schemas/`) pela existência de um arquivo `[CATEGORIA].json`.
2. **Se o arquivo não existe:** O agente deve invocar a API do Gemini para gerar um schema JSON para essa categoria.
3. **Após a geração:** O schema retornado pela IA é salvo localmente como `data/schemas/[CATEGORIA].json` para uso futuro.
4. **Se o arquivo já existe:** O sistema utiliza o schema local, sem a necessidade de chamar a API do Gemini.

Requisitos do Prompt (para geração de novo schema): O prompt para a API do Gemini deve especificar que o schema precisa:

Conter entre 3 a 5 atributos essenciais para a categoria em questão.

Ser otimizado para as restrições de layout de uma etiqueta térmica (espaço vertical limitado).

A saída deve ser um objeto JSON definindo os nomes e descrições dos atributos.

Geração de Atributos do Produto:

Gatilho: A existência de um schema JSON para a categoria do produto.

Ação: Utilizando o schema como guia, o agente deve solicitar à API do Gemini os valores dos atributos para o [NOME_DO_PRODUTO] específico da requisição.

3.2. Restrições para Geração de Elementos Visuais
Todos os elementos visuais (ícones, logos, separadores) a serem renderizados pela biblioteca Pillow devem aderir estritamente às seguintes diretrizes estéticas para garantir a compatibilidade com a impressão térmica.

Estilo Visual: Pixel art.

Paleta de Cores: Estritamente monocromática (preto e branco, 1-bit), sem escalas de cinza, gradientes ou dithering.

Nível de Detalhe: Baixo. Priorizar formas geométricas, silhuetas e ícones de fácil reconhecimento em baixa resolução (300 DPI).

4. Padrões de Desenvolvimento
4.1. Configuração do Ambiente
O ambiente de desenvolvimento padrão do projeto é configurado da seguinte forma:

Virtualização: python -m venv venv

Gerenciamento de Dependências: pip install -r requirements.txt

4.2. Qualidade e Estilo de Código
A consistência do código é mantida através das seguintes ferramentas:

Formatador: black

Linter: ruff

O código deve sempre passar nas verificações de ambas as ferramentas (black . e ruff check .) antes de ser considerado finalizado.

4.3. Protocolo de Testes
A validação da funcionalidade é realizada com testes automatizados.

Framework: pytest

Execução: A suíte de testes é executada com o comando pytest.

Requisito: Todo novo código deve ser coberto por testes unitários correspondentes. A falha em qualquer teste existente invalida a contribuição.

5. Fluxo de Contribuição e Ferramentas
5.1. Modelo de Versionamento e Contribuição
O projeto adota o seguinte fluxo de trabalho baseado em Git:

Branching Model: O desenvolvimento ocorre em branches nomeadas com os prefixos feature/ ou fix/.

Padrão de Commit: As mensagens de commit devem seguir o padrão Conventional Commits.

Exemplo (feature): feat: Adiciona endpoint para renderizar imagem da etiqueta

Exemplo (fix): fix: Corrige falha de conexão com a impressora

5.2. Ferramentas e APIs Externas
Gerenciamento de Configuração: Chaves de API e outras configurações sensíveis devem ser gerenciadas através de um arquivo .env na raiz do projeto e nunca devem ser codificadas diretamente.

API de Geração de Texto: A interação com o Gemini deve ser feita exclusivamente através da biblioteca google-generativeai.

API de Geração de Imagem (Consulta): O modelo gemini-2.5-flash-image-preview pode ser utilizado para ideação e brainstorming de layouts de etiquetas, mas a renderização final e a criação da imagem são de responsabilidade exclusiva da biblioteca Pillow, seguindo as restrições da seção 3.2.