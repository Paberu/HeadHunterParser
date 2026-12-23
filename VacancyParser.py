import logging
import re


logger = logging.getLogger(__name__)

TAXES = 0.13
MIN_DESCRIPTION_LENGTH = 50

# Курсы к рублю. Для валют переписать parse_salary на фабрику функций или вроде того.
COURSES = {
    'USD': 94.15,
    'KZT': 0.21,
    'руб': 1,
    '₽': 1,
    '$': 94.15,
    '€': 100.08,
}

# Ключи без пустой строки; более длинные варианты идут первыми
_CURRENCY_RE = re.compile(
    '|'.join(re.escape(k) for k in sorted(COURSES, key=len, reverse=True))
)
# Число с разрядами, например "100 000" или "1000000"
_NUMBER_RE = re.compile(r'\d+(?:\s\d{3})*')


class VacancyParser:

    @staticmethod
    def parse_title(soup):
        tag = soup.find('h1', attrs={'data-qa': 'vacancy-title'})
        if not tag:
            return None
        return ' '.join(tag.stripped_strings)

    @staticmethod
    def parse_salary(soup):
        """Всегда возвращает список: [max_salary] при успехе, [] если зарплаты нет."""
        salary_tag = soup.find('div', attrs={'data-qa': 'vacancy-salary'})
        if not salary_tag:
            return []
        span = salary_tag.find('span')
        if not span:
            return []

        text = ' '.join(span.stripped_strings)
        text = text.replace('\xa0', ' ').replace('\u202f', ' ')

        currency_match = _CURRENCY_RE.search(text)
        if not currency_match:
            return []
        currency = currency_match.group(0)

        numbers = [int(n.replace(' ', '')) for n in _NUMBER_RE.findall(text)]
        if not numbers:
            return []
        max_salary = max(numbers)

        if 'до вычета' in text.lower():
            max_salary = round(max_salary * (1 - TAXES))

        return [round(max_salary * COURSES[currency])]

    @staticmethod
    def parse_experience(soup):
        tag = soup.find('span', attrs={'data-qa': 'vacancy-experience'})
        if not tag:
            return None
        return ' '.join(tag.stripped_strings)

    @staticmethod
    def parse_key_skills(soup):
        """Современный формат (data-qa="skills-element") + legacy (bloko-tag-list)."""
        modern = [
            el.get_text(strip=True)
            for el in soup.find_all(attrs={'data-qa': 'skills-element'})
        ]
        if modern:
            return modern
        block = soup.find('div', class_='bloko-tag-list')
        if not block:
            return []
        return [s.get_text(strip=True) for s in block.find_all('span')]

    @staticmethod
    def _find_description_element(soup):
        return (
            soup.find(attrs={'data-qa': 'vacancy-branded'})         # branded
            or soup.find(attrs={'data-qa': 'vacancy-description'})  # обычные описания
            or soup.find('div', class_='vacancy-branded-user-content')
            or soup.find('div', class_='g-user-content')            # fallback
        )

    @staticmethod
    def parse_detailed_information(soup, extractor=None):
        """Возвращает dict: text + поля от LLM (requirements, responsibilities, stack, conditions)."""
        empty = {
            "text": "",
            "requirements": [],
            "responsibilities": [],
            "stack": [],
            "conditions": [],
        }

        element = VacancyParser._find_description_element(soup)
        if element is None:
            return empty

        for t in element.find_all(['script', 'style']):
            t.decompose()

        text = element.get_text(separator='\n', strip=True)

        if extractor is None or len(text) < MIN_DESCRIPTION_LENGTH:
            return {**empty, "text": text}

        try:
            result = extractor.run_sync(text)
        except Exception:
            logger.exception("Не удалось извлечь данные из описания вакансии")
            return {**empty, "text": text}

        return {"text": text, **result.output.model_dump()}
