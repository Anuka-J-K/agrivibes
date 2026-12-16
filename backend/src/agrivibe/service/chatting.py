from uuid import uuid4

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, BaseMessage

from agrivibe.agents.orchestrator.memory import FarmerContext
from agrivibe.core.guardrails import record, redact_pii, start_recording
from agrivibe.core.tracing import Observability, run_config
from agrivibe.models.chat import ChatResponse
from agrivibe.service.answering import current_turn
from agrivibe.service.language import SINHALA, LanguageLayer, detect_language


def tools_called(messages: list[BaseMessage]) -> list[str]:
    """Lists the tools the orchestrator called, in order.

    Args:
        messages: The orchestrator's messages for one turn.

    Returns:
        The tool names. A specialist's own tool calls are not here: they stay inside
        the specialist's run.
    """
    return [call["name"] for message in messages if isinstance(message, AIMessage) for call in message.tool_calls]


class ChatService:
    """Runs the farmer's messages through the orchestrator."""

    def __init__(
        self,
        orchestrator,
        tracer: BaseCallbackHandler | None = None,
        observability: Observability | None = None,
        tags: list[str] | None = None,
        language_layer: LanguageLayer | None = None,
    ):
        """Initializes the service.

        Args:
            orchestrator: The agent built by `build_orchestrator`.
            tracer: A callback handler to trace with, or None. Tests pass a recording one.
            observability: Langfuse, one trace per turn with a known id (Lesson 3). Takes precedence over `tracer`.
            tags: Tags for every trace, for example ["guardrails:on"].
            language_layer: Translates Sinhala questions and answers (Case 7). None turns translation off,
                but the language is still detected and returned.
        """
        self.orchestrator = orchestrator
        self.tracer = tracer
        self.observability = observability
        self.tags = tags or []
        self.language_layer = language_layer

    async def chat(self, message: str, user_id: str, thread_id: str | None = None) -> ChatResponse:
        """Sends one message to the orchestrator and returns its reply.

        Args:
            message: What the farmer wrote.
            user_id: Who wrote it. Keys the farmer's long-term memory.
            thread_id: The conversation to continue. A new one is started when empty.

        Returns:
            The reply, the tools the orchestrator called for it, and the saved requirements
            and findings.
        """
        thread_id = thread_id or str(uuid4())
        trace_id, tracer = None, self.tracer
        if self.observability is not None:
            trace_id, tracer = self.observability.new_trace()
        events = start_recording()  # guardrails and tool errors append here during the run
        if redact_pii(message) != message:  # Safety Net: counted, so the rate shows up in Langfuse
            record("pii_redacted", "NIC or phone number hidden from the agents, answer, logs and trace")
        config = run_config("chat", thread_id, tracer, user_id, self.tags)

        # Language Layer, step 1 and 2: find the language; if Sinhala, the agents get an English question.
        language = detect_language(message)
        translate = language == SINHALA and self.language_layer is not None
        question_for_agents = message
        if translate:
            question_for_agents = await self.language_layer.question_to_english(message, config)

        result = await self.orchestrator.ainvoke(
            # The empty findings clear the last question's evidence (see merge_findings).
            {"messages": [{"role": "user", "content": question_for_agents}], "findings": {}},
            config,
            context=FarmerContext(user_id=user_id),
        )

        # Language Layer, step 3 and 4: translate the English answer back and check its numbers.
        answer = result["messages"][-1].text
        if translate:
            answer = await self.language_layer.answer_in_sinhala(answer, config)

        if self.observability is not None and trace_id is not None:
            self.observability.record_events(trace_id, events)
        # Safety Net: the reply never carries a NIC or phone number, not even an echo of the farmer's own.
        return ChatResponse(
            message=redact_pii(message),
            user_id=user_id,
            thread_id=thread_id,
            answer=redact_pii(answer),
            language=language,
            tools_called=tools_called(current_turn(result["messages"])),
            requirements=result.get("requirements"),
            findings=redact_pii(result.get("findings") or {}),
            trace_id=trace_id,
            guardrails=sorted({name for name, _ in events}),
        )
