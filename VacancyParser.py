import re


# для валют переписать parse_salary на фабрику функций или вроде того
TAXES = 0.13
COURSES = {
    'USD': 94.15,
    'KZT': 0.21,
    'руб': 1,
    '₽': 1,
    '$': 94.15,
    '€': 100.08,
    '': 1
}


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
        salary = ''.join(span.stripped_strings).replace('\xa0', '')

        currency_template = r'(' + '|'.join(re.escape(k) for k in COURSES.keys()) + r')(.*)'
        try:
            currency, tax_flag = re.compile(currency_template).findall(salary)[0]
        except IndexError:
            return []

        numbers = re.findall(r'(\d{3,7})', salary)
        if not numbers:
            return []
        max_salary = max(map(int, numbers))
        if 'до вычета' in tax_flag:
            max_salary = round(max_salary * (1 - TAXES))
        return [max_salary * COURSES[currency]]     # ← было int, стало list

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
            or soup.find(attrs={'data-qa': 'vacancy-description'})  # обычные (ваш случай)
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

        if extractor is None or len(text) < 50:
            return {**empty, "text": text}

        result = extractor.run_sync(text)
        return {"text": text, **result.output.model_dump()}