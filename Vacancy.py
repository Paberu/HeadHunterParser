from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from VacancyParser import VacancyParser


logger = logging.getLogger(__name__)

HH_VACANCY_URL = "https://hh.ru/vacancy/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/133.0.0.0 Safari/537.36"
}
RAW_DIR = Path("vacancies/raw")
CLEAN_DIR = Path("vacancies/clean")
TITLE_SELECTOR = {'data-qa': 'vacancy-title'}


def _is_vacancy_page(soup: BeautifulSoup) -> bool:
    return soup.find('h1', attrs=TITLE_SELECTOR) is not None


def _fetch_soup(id, max_attempts: int = 5, delay: float = 2.0) -> BeautifulSoup:
    """Загружает страницу вакансии. Повторяет попытку при ошибке сети или неполной странице."""
    url = f"{HH_VACANCY_URL}{id}"
    for attempt in range(1, max_attempts + 1):
        try:
            r = requests.get(url, headers=HEADERS, timeout=15)
            r.raise_for_status()
        except requests.RequestException as e:
            logger.warning("Попытка %d/%d для вакансии %s: %s", attempt, max_attempts, id, e)
        else:
            soup = BeautifulSoup(r.text, 'lxml')
            if _is_vacancy_page(soup):
                return soup
            logger.warning("Попытка %d/%d для вакансии %s: нет заголовка вакансии",
                           attempt, max_attempts, id)
        if attempt < max_attempts:
            time.sleep(delay)
    raise RuntimeError(f"Не удалось загрузить вакансию {id} за {max_attempts} попыток")


@dataclass
class Vacancy:
    id: str
    title: str | None
    salary: list
    experience: str | None
    detailed_information: dict
    key_skills: list

    def __str__(self) -> str:
        return f'{self.id} {self.title}'

    # --- сериализация ---

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, vacancy_dict: dict) -> Vacancy:
        return cls(**vacancy_dict)

    def save_json(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
        return path

    @classmethod
    def load_json(cls, path: str | Path) -> Vacancy:
        with Path(path).open(encoding="utf-8") as f:
            return cls.from_dict(json.load(f))

    # --- разбор страницы ---

    @classmethod
    def from_soup(cls, id, soup: BeautifulSoup, extractor=None) -> Vacancy:
        # parse_detailed_information удаляет script/style, поэтому вызывается последним
        return cls(
            id=str(id),
            title=VacancyParser.parse_title(soup),
            salary=VacancyParser.parse_salary(soup),
            experience=VacancyParser.parse_experience(soup),
            key_skills=VacancyParser.parse_key_skills(soup),
            detailed_information=VacancyParser.parse_detailed_information(soup, extractor=extractor),
        )

    @classmethod
    def create_vacancy_from_id(cls, id, extractor=None) -> Vacancy:
        soup = _fetch_soup(id)
        return cls.from_soup(id, soup, extractor=extractor)

    @classmethod
    def from_html_file(cls, id, path: str | Path, extractor=None) -> Vacancy:
        with Path(path).open(encoding="utf-8") as f:
            soup = BeautifulSoup(f.read(), 'lxml')
        return cls.from_soup(id, soup, extractor=extractor)

    @classmethod
    def save_vacancy_to_file(cls, id, directory: str | Path = RAW_DIR) -> Path:
        """Скачивает страницу вакансии и сохраняет её HTML в directory/{id}.html."""
        soup = _fetch_soup(id)
        path = Path(directory) / f"{id}.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            f.write(str(soup))
        return path


if __name__ == "__main__":
    from agent import make_extractor

    logging.basicConfig(level=logging.INFO)

    vacancy_id = input("ID вакансии: ").strip()
    raw_path = RAW_DIR / f"{vacancy_id}.html"

    if not vacancy_id or not raw_path.is_file():
        print(f"Файл не найден: {raw_path}")
        raise SystemExit(1)

    extractor = make_extractor()
    vacancy = Vacancy.from_html_file(vacancy_id, raw_path, extractor=extractor)

    clean_path = vacancy.save_json(CLEAN_DIR / f"{vacancy_id}.json")
    print(f"Сохранено: {clean_path}")
