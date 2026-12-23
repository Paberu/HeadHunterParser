import os

from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider


MODEL_NAME = "gpt-4.1-mini"
BASE_URL = "https://api.aitunnel.ru/v1/"
API_KEY_ENV = "AITUNNEL_API_KEY"


class VacancyExtract(BaseModel):
    """Структурированные данные, извлечённые из описания вакансии."""
    requirements: list[str] = Field(
        description="Что кандидату нужно: опыт, знания, требования"
    )
    responsibilities: list[str] = Field(
        description="Что нужно делать: задачи, обязанности"
    )
    stack: list[str] = Field(
        description="Технологии и инструменты, явно упомянутые в тексте"
    )
    conditions: list[str] = Field(
        description="Что предлагает работодатель: ДМС, удалёнка, оформление и т. п."
    )


def make_extractor() -> Agent[None, VacancyExtract]:
    api_key = os.getenv(API_KEY_ENV)
    if not api_key:
        raise RuntimeError(f"Не задана переменная окружения {API_KEY_ENV}")

    return Agent(
        OpenAIChatModel(
            MODEL_NAME,
            provider=OpenAIProvider(base_url=BASE_URL, api_key=api_key),
        ),
        output_type=VacancyExtract,
        retries=2,
        system_prompt=(
            "Ты — парсер описаний вакансий. Извлекай только то, что буквально "
            "написано в тексте. Не додумывай стек, если он не упомянут. "
            "Формулируй требования и обязанности максимально близко к тексту, "
            "на языке оригинала. Если информации для поля нет — верни пустой список."
        ),
    )
