from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Any


DEFAULT_WORK_TYPES = [
    "Комплексна діагностика",
    "Комплексне ТО",
    "Компʼютерна діагностика",
    "Діагностика ДВЗ",
    "Заміна оливи ДВЗ",
    "Заміна масла в АКПП",
    "Заміна оливи в передньому / задньому редукторі",
    "Заміна свічок запалення",
    "Заміна ланцюгів ГРМ",
    "Заміна помпи",
    "Заміна термостату",
    "Заміна приводного ременя",
    "Заміна сайлентблоків",
    "Ремонт електропроводки",
    "Зняття / встановлення деталі",
    "Слюсарні роботи",
    "Інший варіант",
]


@dataclass
class CallAnalysis:
    request_type: str = "Консультація"
    branch: str = ""
    manager: str = ""

    # Оцінки 1/0, які потім ідуть у таблицю
    intro: int = 0
    body_known: int = 0
    year_known: int = 0
    mileage_known: int = 0
    offered_diagnostics: int = 0
    asked_previous_works: int = 0
    service_date: str = ""
    goodbye: int = 0
    work_type: str = "Інший варіант"
    followed_top100: int = 0

    missing_recommendations: str = ""
    result: str = "Консультація"
    manager_score: int = 0
    parts: str = "не визначено"
    comment: str = ""
    call_ok: int = 0

    @property
    def points(self) -> int:
        return sum([
            self.intro,
            self.body_known,
            self.year_known,
            self.mileage_known,
            self.offered_diagnostics,
            self.asked_previous_works,
            self.goodbye,
            self.followed_top100,
        ])

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["points"] = self.points
        return data


class CallAnalyzer:
    def __init__(self, openai_api_key: str = "", model: str = "", work_types: list[str] | None = None):
        self.openai_api_key = openai_api_key
        self.model = model
        self.work_types = work_types or DEFAULT_WORK_TYPES

    def analyze(self, transcript: str, file_name: str = "") -> CallAnalysis:
        # Якщо немає API key — завжди працюємо локально правилами.
        if not self.openai_api_key:
            return self._heuristic_analysis(transcript, file_name=file_name)

        # Якщо ключ є, можна підключити OpenAI-аналіз. Але навіть тоді є fallback.
        try:
            return self._openai_analysis(transcript, file_name=file_name)
        except Exception:
            return self._heuristic_analysis(transcript, file_name=file_name)

    def _openai_analysis(self, transcript: str, file_name: str = "") -> CallAnalysis:
        import json
        from openai import OpenAI

        client = OpenAI(api_key=self.openai_api_key)
        prompt = f"""
Ти QA-аналітик дзвінків автосервісу. Поверни лише JSON.
Усі поля intro, body_known, year_known, mileage_known, offered_diagnostics,
asked_previous_works, goodbye, followed_top100, call_ok мають бути 1 або 0.

Типи робіт, обери один найближчий:
{json.dumps(self.work_types, ensure_ascii=False)}

Поля JSON:
request_type, branch, manager, intro, body_known, year_known, mileage_known,
offered_diagnostics, asked_previous_works, service_date, goodbye, work_type,
followed_top100, missing_recommendations, result, manager_score, parts, comment, call_ok.

Важливо:
missing_recommendations — це короткий список порушених пунктів без пояснень.
comment — це людський коментар, що саме зробив/не зробив менеджер. Не дублюй missing_recommendations.

Якщо дзвінок з клієнтом не ОК або менеджер відповів погано/некоректно,
call_ok=0, а в comment чітко напиши: "Дзвінок не ОК: ...".

Файл: {file_name}
Транскрипція:
{transcript[:25000]}
"""
        response = client.chat.completions.create(
            model=self.model,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        data = json.loads(response.choices[0].message.content or "{}")
        result = CallAnalysis()
        for key, value in data.items():
            if hasattr(result, key):
                setattr(result, key, value)
        self._normalize(result)
        if result.comment.strip() == result.missing_recommendations.strip():
            result.comment = self._build_comment_from_analysis(result, transcript.lower())
        return result

    def _heuristic_analysis(self, transcript: str, file_name: str = "") -> CallAnalysis:
        text = (transcript or "").lower()
        result = CallAnalysis()

        result.request_type = self._detect_request_type(text)
        result.work_type = self._detect_work_type(text)
        result.result = self._detect_result(text)
        result.parts = self._detect_parts(text)
        result.service_date = self._detect_service_date(text)

        # 1/0 оцінювання
        result.intro = int(any(x in text for x in [
            "доброго дня", "добрий день", "доброго", "вітаю", "здравствуйте", "добрый день", "алло"
        ]))

        # ВАЖЛИВО: бал ставиться не лише тоді, коли менеджер спитав кузов,
        # а й тоді, коли клієнт сам назвав модель/кузов авто: X3F85, BMW X5, E70, G30 тощо.
        result.body_known = int(self._has_car_model_or_body(text))

        result.year_known = int(self._has_year_info(text))
        result.mileage_known = int(any(x in text for x in [
            "пробіг", "кілометраж", "скільки пробіг", "пробег", "километраж", "тис. км", "тисяч"
        ]))
        result.offered_diagnostics = int(any(x in text for x in [
            "діагност", "диагност", "перевірити", "проверить", "оглянути", "осмотр", "комплексн"
        ]))
        result.asked_previous_works = int(any(x in text for x in [
            "що робили", "робили раніше", "раніше", "міняли", "замінили", "меняли", "уже робили",
            "попередн", "до цього", "перед цим"
        ]))
        result.goodbye = int(any(x in text for x in [
            "до побачення", "гарного дня", "дякую", "дякуємо", "всього доброго", "до свидания"
        ]))
        result.followed_top100 = int(any(x in text for x in [
            "рекоменд", "потрібно", "треба", "краще", "варто", "можемо", "пропоную", "раджу"
        ]))

        problems = []
        if len(text.strip()) < 80:
            problems.append("транскрипція коротка або розмова погано розпізнана")
        if result.intro == 0:
            problems.append("немає нормального привітання")
        if result.body_known == 0:
            problems.append("не визначено модель/кузов/тип авто")
        if result.year_known == 0:
            problems.append("не уточнено рік авто")
        if result.mileage_known == 0:
            problems.append("не уточнено пробіг")
        if result.offered_diagnostics == 0:
            problems.append("не запропоновано діагностику/перевірку")
        if result.asked_previous_works == 0:
            problems.append("не уточнено попередні роботи")
        if result.goodbye == 0:
            problems.append("немає коректного завершення розмови")
        if result.followed_top100 == 0:
            problems.append("не простежуються рекомендації менеджера")

        # Розділяємо справді грубі фрази і мʼякі сумнівні фрази.
        # Наприклад, "не знаю" може сказати клієнт або це може бути частиною нормальної фрази,
        # тому вона не повинна автоматично робити сильний дзвінок червоним.
        critical_bad_phrases = [
            "це не до мене",
            "ваші проблеми",
            "мені все одно",
            "я вам нічого не скажу",
            "самі шукайте",
            "самi шукайте",
        ]
        soft_bad_phrases = [
            "не знаю",
            "не можу допомогти",
            "не буду",
        ]

        has_critical_bad_phrase = any(x in text for x in critical_bad_phrases)
        has_soft_bad_phrase = any(x in text for x in soft_bad_phrases)

        if has_critical_bad_phrase:
            problems.append("менеджер відповідає некоректно або непрофесійно")
        elif has_soft_bad_phrase:
            problems.append("є фрази, які варто перевірити вручну")

        result.manager_score = int(round(result.points / 8 * 100))

        # Колонка "Що не дотримано" — тут залишаємо ВСІ недоліки,
        # навіть другорядні: рік, пробіг, прощання, попередні роботи.
        result.missing_recommendations = (
            "; ".join(problems) if problems else "Критичних пропусків не виявлено"
        )

        # Пріоритети оцінювання:
        # 1) Критичні проблеми — реально погана відповідь/неможливо коректно допомогти клієнту.
        # 2) Другорядні проблеми — рік, пробіг, попередні роботи, прощання.
        #    Вони знімають бали, але самі по собі НЕ роблять дзвінок "не ОК".
        critical_problems: list[str] = []
        minor_problems: list[str] = []

        # Критично: не визначено авто / модель / кузов.
        # Без цього складно підібрати роботу або запчастини.
        if result.body_known == 0:
            critical_problems.append("не визначено модель/кузов/тип авто")

        # Критично: менеджер не запропонував рішення/діагностику,
        # якщо клієнта не доведено до запису.
        if result.offered_diagnostics == 0 and result.result != "Запис":
            critical_problems.append("не запропоновано діагностику/перевірку або інше зрозуміле рішення")

        # Критично: немає жодних рекомендацій/пояснень клієнту.
        if result.followed_top100 == 0:
            critical_problems.append("менеджер не надав чітких рекомендацій клієнту")

        # Критично завжди: справді груба або непрофесійна відповідь.
        if has_critical_bad_phrase:
            critical_problems.append("менеджер відповідає некоректно або непрофесійно")

        # Мʼякі сумнівні фрази не роблять дзвінок автоматично червоним,
        # якщо оцінка нормальна або клієнта доведено до запису.
        if has_soft_bad_phrase and result.points < 5 and result.result != "Запис":
            critical_problems.append("менеджер міг відповісти недостатньо впевнено або неповно")

        # Другорядні недоліки: впливають на бали та колонку "Що не дотримано",
        # але не обов'язково роблять дзвінок червоним.
        if result.intro == 0:
            minor_problems.append("немає нормального привітання")
        if result.year_known == 0:
            minor_problems.append("не уточнено рік авто")
        if result.mileage_known == 0:
            minor_problems.append("не уточнено пробіг")
        if result.asked_previous_works == 0:
            minor_problems.append("не уточнено попередні роботи")
        if result.goodbye == 0:
            minor_problems.append("немає коректного завершення розмови")

        result.comment = self._build_comment_from_priority(
            result=result,
            critical_problems=critical_problems,
            minor_problems=minor_problems,
        )

        # Статус синхронізується з коментарем:
        # "Дзвінок не ОК" = червоний, "Дзвінок ОК" = зелений.
        self._sync_call_status_with_comment(result)

        return result

    def _sync_call_status_with_comment(self, result: CallAnalysis) -> None:
        comment = (result.comment or "").strip().lower()
        if comment.startswith("дзвінок не ок"):
            result.call_ok = 0
        elif comment.startswith("дзвінок ок"):
            result.call_ok = 1

    def _normalize(self, result: CallAnalysis) -> None:
        for field in [
            "intro", "body_known", "year_known", "mileage_known", "offered_diagnostics",
            "asked_previous_works", "goodbye", "followed_top100", "call_ok",
        ]:
            value = getattr(result, field, 0)
            setattr(result, field, 1 if str(value).strip().lower() in {"1", "true", "так", "yes"} else 0)
        try:
            result.manager_score = max(0, min(100, int(float(result.manager_score))))
        except Exception:
            result.manager_score = int(round(result.points / 8 * 100))
        if result.work_type not in self.work_types:
            result.work_type = self._detect_work_type(result.work_type.lower())
        if not result.comment:
            result.comment = self._build_comment_from_analysis(result, "")
        self._sync_call_status_with_comment(result)

    def _build_comment_from_analysis(self, result: CallAnalysis, text: str, has_bad_phrase: bool = False) -> str:
        """
        Сумісність зі старим викликом.
        Основна логіка тепер у _build_comment_from_priority().
        """
        critical_problems: list[str] = []
        minor_problems: list[str] = []

        if result.body_known == 0:
            critical_problems.append("не визначено модель/кузов/тип авто")
        if result.offered_diagnostics == 0 and result.result != "Запис":
            critical_problems.append("не запропоновано діагностику/перевірку або інше зрозуміле рішення")
        if result.followed_top100 == 0:
            critical_problems.append("менеджер не надав чітких рекомендацій клієнту")
        if has_bad_phrase:
            critical_problems.append("менеджер відповідає некоректно або непрофесійно")

        if result.intro == 0:
            minor_problems.append("немає нормального привітання")
        if result.year_known == 0:
            minor_problems.append("не уточнено рік авто")
        if result.mileage_known == 0:
            minor_problems.append("не уточнено пробіг")
        if result.asked_previous_works == 0:
            minor_problems.append("не уточнено попередні роботи")
        if result.goodbye == 0:
            minor_problems.append("немає коректного завершення розмови")

        return self._build_comment_from_priority(result, critical_problems, minor_problems)

    def _build_comment_from_priority(
        self,
        result: CallAnalysis,
        critical_problems: list[str],
        minor_problems: list[str],
    ) -> str:
        """
        Формує людський коментар за пріоритетами.

        Важливо:
        - рік авто і пробіг НЕ є критичними самі по собі;
        - вони знімають бали і йдуть у "Що не дотримано";
        - червоний статус ставиться тільки для критичних проблем.
        """

        if critical_problems:
            result.call_ok = 0
            return "Дзвінок не ОК: " + "; ".join(critical_problems) + "."

        # Якщо клієнта довели до запису, дзвінок ОК навіть з дрібними недоліками.
        if result.result == "Запис":
            result.call_ok = 1
            if minor_problems:
                return (
                    "Дзвінок ОК: клієнта доведено до запису, але є незначні недоліки — "
                    + "; ".join(minor_problems)
                    + "."
                )
            return "Дзвінок ОК: клієнта доведено до запису, розмова проведена коректно."

        # Якщо це консультація і балів достатньо — не робимо дзвінок червоним.
        if result.points >= 5:
            result.call_ok = 1
            if minor_problems:
                return (
                    "Дзвінок ОК: консультацію надано, але є незначні недоліки — "
                    + "; ".join(minor_problems)
                    + "."
                )
            return "Дзвінок ОК: консультацію надано, критичних помилок не виявлено."

        # Якщо критичних проблем немає, але бал дуже низький — це вже слабка розмова.
        result.call_ok = 0
        if minor_problems:
            return (
                "Дзвінок не ОК: менеджер не зібрав достатньо даних для якісної консультації — "
                + "; ".join(minor_problems)
                + "."
            )

        return "Дзвінок не ОК: потрібна ручна перевірка якості розмови."

    def _has_car_model_or_body(self, text: str) -> bool:
        """
        Визначає, що авто/кузов/модель відомі.
        Працює і тоді, коли клієнт сам назвав авто: X3F85, BMW X5, E70, G30, W212 тощо.
        """
        car_words = [
            "кузов", "модель", "авто", "машина", "седан", "універсал", "хетчбек",
            "позашляховик", "кросовер", "suv",
            "bmw", "бмв", "audi", "ауді", "mercedes", "мерседес", "benz",
            "volkswagen", "фольксваген", "toyota", "тойота", "honda", "хонда",
            "mazda", "мазда", "skoda", "шкода", "renault", "рено", "ford", "форд",
            "kia", "hyundai", "хюндай", "nissan", "ніссан", "lexus", "лексус",
            "porsche", "порше", "volvo", "вольво",
        ]

        model_patterns = [
            r"\bx\s?\d\b",                 # X3, X5, X6
            r"\bx\d[a-z0-9]{1,5}\b",       # X3F85
            r"\bf\s?\d{2}\b",              # F85
            r"\be\s?\d{2}\b",              # E70
            r"\bg\s?\d{2}\b",              # G30
            r"\bw\s?\d{3}\b",              # W212
            r"\bq\s?\d\b",                 # Q7, Q5
            r"\ba\s?\d\b",                 # A6, A4
            r"\bgl[akcse]?\s?\d{0,3}\b",   # GLC, GLE, GLS
            r"\b\d{3}\s?[id]\b",           # 320i, 530d
            r"\b\d{3}[a-z]\b",             # 320i, 530d
        ]

        if any(word in text for word in car_words):
            return True

        return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in model_patterns)

    def _has_year_info(self, text: str) -> bool:
        if any(x in text for x in ["якого року", "рік", "року", "випуск", "год выпуска", "какого года"]):
            return True

        # Роки випуску авто, наприклад 2008, 2015, 2020.
        return bool(re.search(r"\b(19[8-9]\d|20[0-3]\d)\b", text))

    def _detect_request_type(self, text: str) -> str:
        if any(x in text for x in ["запис", "записати", "запиш", "приїхати", "приїжджайте"]):
            return "Запис на сервіс"
        if any(x in text for x in ["ціна", "вартість", "скільки", "коштує", "прайс"]):
            return "Консультація щодо вартості"
        if any(x in text for x in ["передзвон", "перезвон", "зателефонувати"]):
            return "Передзвонити клієнту"
        return "Консультація"

    def _detect_result(self, text: str) -> str:
        if any(x in text for x in ["запис", "записати", "запишемо", "приїжджайте", "можете під'їхати"]):
            return "Запис"
        if any(x in text for x in ["передзвон", "перезвон", "зателефонувати"]):
            return "Передзвонити"
        if any(x in text for x in ["відмова", "не підходить", "не буду"]):
            return "Відмова"
        return "Консультація"

    def _detect_parts(self, text: str) -> str:
        if any(x in text for x in ["наші запчастини", "наші деталі", "у нас є"]):
            return "Наші"
        if any(x in text for x in ["ваші запчастини", "свої запчастини", "запчастини клієнта"]):
            return "клієнта"
        return "не визначено"

    def _detect_service_date(self, text: str) -> str:
        patterns = [
            r"(сьогодні|завтра|післязавтра)",
            r"\b\d{1,2}[:.]\d{2}\b",
            r"\b\d{1,2}\s?(січня|лютого|березня|квітня|травня|червня|липня|серпня|вересня|жовтня|листопада|грудня)\b",
        ]
        found = []
        for pattern in patterns:
            found.extend(re.findall(pattern, text))
        return ", ".join([x if isinstance(x, str) else " ".join(x) for x in found[:3]])

    def _detect_work_type(self, text: str) -> str:
        rules = [
            ("грм", "Заміна ланцюгів ГРМ"),
            ("свіч", "Заміна свічок запалення"),
            ("свеч", "Заміна свічок запалення"),
            ("акпп", "Заміна масла в АКПП"),
            ("короб", "Заміна масла в АКПП"),
            ("олив", "Заміна оливи ДВЗ"),
            ("масл", "Заміна оливи ДВЗ"),
            ("діагност", "Комплексна діагностика"),
            ("диагност", "Комплексна діагностика"),
            ("комп'ютер", "Компʼютерна діагностика"),
            ("компьютер", "Компʼютерна діагностика"),
            ("то", "Комплексне ТО"),
            ("помп", "Заміна помпи"),
            ("термостат", "Заміна термостату"),
            ("ремін", "Заміна приводного ременя"),
            ("ремень", "Заміна приводного ременя"),
            ("сайлент", "Заміна сайлентблоків"),
            ("електропровод", "Ремонт електропроводки"),
            ("электропровод", "Ремонт електропроводки"),
            ("зняти", "Зняття / встановлення деталі"),
            ("встановити", "Зняття / встановлення деталі"),
            ("слюсар", "Слюсарні роботи"),
        ]
        for needle, label in rules:
            if needle in text:
                return label
        return "Інший варіант"
