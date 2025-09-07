"""Executor do Agente para o Selo de Prometeu."""

import logging
import uuid
from collections.abc import AsyncGenerator

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.types import AgentCard
from a2a.utils import new_agent_text_message
from google.adk.agents import Agent
from google.adk.events import Event as ADKEvent
from google.adk.runners import Runner
from google.adk.sessions import Session as ADKSession
from google.genai import types as adk_types

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LabelAgentExecutor(AgentExecutor):
    """Executor que gerencia a lógica de execução do Label Agent."""

    def __init__(self, agent: Agent, agent_card: AgentCard, runner: Runner):
        logger.info(f"Inicializando LabelAgentExecutor para o agente: {agent.name}")
        self.agent = agent
        self.agent_card = agent_card
        self.runner = runner
        self.session_service = runner.session_service

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Executa a lógica do agente para um determinado contexto de requisição."""
        try:
            user_input = context.get_user_input()
            if not user_input:
                raise ValueError("O prompt do usuário não pode ser vazio.")

            logger.info(f"Executando o {self.agent.name} com o prompt: '{user_input[:100]}...'")

            # Para nosso caso de uso, cada requisição é uma nova conversa.
            # Usamos o task_id como session_id para manter as execuções isoladas.
            session_id = context.task_id or str(uuid.uuid4())
            user_id = "selo_de_prometeu_user"

            await self._ensure_adk_session(user_id, session_id)

            final_response = await self._run_agent_and_get_response(
                user_input, user_id, session_id
            )

            # Envia a resposta final de volta para a fila de eventos do servidor A2A
            event_queue.enqueue_event(
                new_agent_text_message(
                    text=final_response,
                    context_id=context.context_id,
                    task_id=context.task_id,
                )
            )

        except Exception as e:
            logger.error(f"Erro ao executar o {self.agent.name}: {e}", exc_info=True)
            # Em caso de erro, envia uma mensagem de erro
            event_queue.enqueue_event(
                new_agent_text_message(
                    text=f"Erro ao processar a requisição: {e}",
                    context_id=context.context_id,
                    task_id=context.task_id,
                )
            )

    async def _ensure_adk_session(self, user_id: str, session_id: str) -> None:
        """Garante que uma sessão ADK exista, criando uma se necessário."""
        adk_session: ADKSession | None = await self.session_service.get_session(
            app_name=self.runner.app_name, user_id=user_id, session_id=session_id
        )
        if not adk_session:
            await self.session_service.create_session(
                app_name=self.runner.app_name,
                user_id=user_id,
                session_id=session_id,
            )
            logger.info(f"Sessão ADK criada: {session_id}")

    async def _run_agent_and_get_response(
        self, user_input: str, user_id: str, session_id: str
    ) -> str:
        """Executa o ADK Runner e extrai a resposta de texto final."""
        request_content = adk_types.Content(
            role="user", parts=[adk_types.Part(text=user_input)]
        )

        events_async: AsyncGenerator[ADKEvent, None] = self.runner.run_async(
            user_id=user_id, session_id=session_id, new_message=request_content
        )

        final_message_text = ""
        async for event in events_async:
            if event.is_final_response() and event.content and event.content.parts:
                final_message_text = "".join(
                    p.text for p in event.content.parts if p.text
                )
                logger.info("Resposta final do agente recebida.")
                break
        
        if not final_message_text:
            raise RuntimeError("O agente não produziu uma resposta de texto final.")

        return final_message_text
