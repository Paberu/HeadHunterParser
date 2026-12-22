import os

from pydantic import BaseModel
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider


class VacancyExtract(BaseModel):
    """Структурированные данные, извлечённые из описания вакансии."""
    requirements: list[str]      # «что от тебя хотят»: опыт, знания, требования
    responsibilities: list[str]  # «что надо делать»: задачи, обязанности
    stack: list[str]             # технологии, инструменты
    conditions: list[str]        # «что предлагают»: ДМС, удалёнка, оформление


def make_extractor() -> Agent:
    return Agent(
        OpenAIChatModel(
            "gpt-4.1-mini",
            provider=OpenAIProvider(
                base_url="https://api.aitunnel.ru/v1/",
                api_key=os.getenv("AITUNNEL_API_KEY"),
            ),
        ),
        output_type=VacancyExtract,
        system_prompt=(
            "Ты — парсер описаний вакансий. Извлекай только то, что буквально "
            "написано в тексте. Не додумывай стек, если он не упомянут. "
            "Формулируй требования и обязанности максимально близко к тексту. "
            "Если информации для поля нет — верни пустой список."
        ),
    )
