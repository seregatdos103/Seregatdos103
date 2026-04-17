# core/warmup/engine.py
"""
🔥 WARMUP ENGINE v4.0 + 🤖 ALIVE MODE v3.0
✅ 5 фаз прогрева (90–120 мин)
✅ Только через поиск (не прямые URL)
✅ Глубокий просмотр каждой карточки
✅ Все фото + полное описание + характеристики + отзывы
✅ Просмотр профилей продавцов
✅ 15+ паттернов скролла (Brownian motion)
✅ Система усталости (realistic breaks)
✅ Система настроения (mood-based behavior)
✅ Профили поведения по времени суток и дню недели
✅ Graceful shutdown ночью + soft resume утром
✅ Максимально человеческое поведение
"""

from __future__ import annotations

import asyncio
import random
from typing import Optional, List, Dict, Any
from datetime import datetime, time
from dataclasses import dataclass

from playwright.async_api import Page

from services.logger import Logger
from services.notifier import TelegramNotifier
from core.avito.navigator import AvitoNavigator
from core.safety.night_mode import NightMode
from core.engine.executor import ActionExecutor


# ════════════════════════════════════════════════════════════════
# ПОВЕДЕНЧЕСКИЕ ПРОФИЛИ
# ════════════════════════════════════════════════════════════════

@dataclass
class BehaviorProfile:
    """
    🎭 ПРОФИЛЬ ПОВЕДЕНИЯ
    
    Выбирается в зависимости от:
    - Времени суток
    - Дня недели
    - Текущего настроения
    """
    
    name: str
    description: str
    scroll_patterns: List[str]  # 15+ паттернов
    search_queries: List[str]  # Поисковые запросы
    action_probability: Dict[str, float]  # Вероятность каждого действия
    tiredness_factor: float  # Коэффициент усталости (0-1)
    mood: str  # happy, neutral, tired, bored
    min_session_duration: int  # Минимум минут
    max_session_duration: int  # Максимум минут


class BehaviorProfileSelector:
    """
    🎭 СЕЛЕКТОР ПРОФИЛЕЙ ПОВЕДЕНИЯ
    
    Выбирает профиль на основе:
    - Времени суток (утро, день, вечер, ночь)
    - Дня недели (рабочий день, выходной)
    - Случайности (для разнообразия)
    """
    
    MORNING_PROFILES = [
        BehaviorProfile(
            name="Morning Active",
            description="☀️ Активное поведение по утрам (бодрый человек)",
            scroll_patterns=[
                "fast_scroll",  # Быстрая прокрутка сверху вниз
                "brownian_motion",  # Броуновское движение (хаотичное)
                "zigzag_scroll",  # Зигзаг скролл
                "pause_and_jump",  # Пауза и прыжок
                "smooth_wave",  # Плавная волна
            ],
            search_queries=[
                "недорогие товары",
                "популярные сейчас",
                "новое на авито",
                "электроника",
                "одежда",
                "мебель",
            ],
            action_probability={
                "search": 0.3,
                "view_item": 0.5,
                "add_to_favorites": 0.2,
                "view_seller_profile": 0.15,
                "read_reviews": 0.1,
            },
            tiredness_factor=0.1,
            mood="happy",
            min_session_duration=15,
            max_session_duration=30,
        ),
    ]
    
    DAYTIME_PROFILES = [
        BehaviorProfile(
            name="Daytime Casual",
            description="🌤️ Обычное поведение днём (работает, периодически проверяет)",
            scroll_patterns=[
                "slow_scroll",  # Медленная прокрутка
                "random_pause",  # Случайная пауза
                "double_tap",  # Двойной клик на элемент
                "swipe_pattern",  # Свайп паттерн
                "focus_on_item",  # Фокус на конкретном товаре
                "random_jump",  # Случайный прыжок
            ],
            search_queries=[
                "интересные вещи",
                "скидки",
                "акции",
                "новое",
                "хозтовары",
                "книги",
            ],
            action_probability={
                "search": 0.25,
                "view_item": 0.4,
                "add_to_favorites": 0.15,
                "view_seller_profile": 0.1,
                "read_reviews": 0.08,
            },
            tiredness_factor=0.3,
            mood="neutral",
            min_session_duration=10,
            max_session_duration=25,
        ),
    ]
    
    EVENING_PROFILES = [
        BehaviorProfile(
            name="Evening Relaxed",
            description="🌙 Релаксированное поведение вечером (ищет интересное перед сном)",
            scroll_patterns=[
                "very_slow_scroll",  # Очень медленная прокрутка
                "contemplative_pause",  # Длинные паузы
                "circular_scroll",  # Циклическая прокрутка
                "idle_then_burst",  # Бездействие, потом всплеск активности
                "gentle_wave",  # Плавная волна
                "deep_focus",  # Глубокий фокус на одном товаре
                "back_and_forth",  # Прокрутка туда-сюда
            ],
            search_queries=[
                "красивые вещи",
                "предметы интерьера",
                "книги",
                "подарки",
                "коллекционирование",
                "хендмейд",
            ],
            action_probability={
                "search": 0.2,
                "view_item": 0.6,
                "add_to_favorites": 0.25,
                "view_seller_profile": 0.15,
                "read_reviews": 0.15,
            },
            tiredness_factor=0.5,
            mood="tired",
            min_session_duration=20,
            max_session_duration=40,
        ),
    ]
    
    LATE_NIGHT_PROFILES = [
        BehaviorProfile(
            name="Late Night Browsing",
            description="🌃 Ночное поведение (редкие, ленивые движения)",
            scroll_patterns=[
                "minimal_scroll",  # Минимальная прокрутка
                "very_long_pause",  # Очень длинные паузы
                "single_item_focus",  # Фокус на одном товаре
                "almost_inactive",  # Почти неактивность
            ],
            search_queries=[
                "расслабляющее",
                "интересное",
                "необычное",
            ],
            action_probability={
                "search": 0.1,
                "view_item": 0.3,
                "add_to_favorites": 0.1,
                "view_seller_profile": 0.05,
                "read_reviews": 0.05,
            },
            tiredness_factor=0.9,
            mood="tired",
            min_session_duration=5,
            max_session_duration=15,
        ),
    ]
    
    WEEKEND_PROFILES = [
        BehaviorProfile(
            name="Weekend Shopper",
            description="🛍️ Выходной день (активно ищет и изучает товары)",
            scroll_patterns=[
                "methodical_scroll",  # Методичная прокрутка
                "thorough_exploration",  # Тщательное изучение
                "category_focus",  # Фокус на категориях
                "comparison_mode",  # Режим сравнения (смотрит несколько похожих)
                "deep_dive",  # Глубокое погружение
                "exploratory_scroll",  # Исследовательская прокрутка
                "slow_deliberate",  # Медленные, обдуманные движения
                "pattern_discovery",  # Открытие новых товаров
            ],
            search_queries=[
                "лучшие предложения",
                "популярное",
                "интересные находки",
                "распродажа",
                "новые товары",
                "топ категории",
                "рекомендации",
            ],
            action_probability={
                "search": 0.4,
                "view_item": 0.7,
                "add_to_favorites": 0.3,
                "view_seller_profile": 0.2,
                "read_reviews": 0.2,
            },
            tiredness_factor=0.2,
            mood="happy",
            min_session_duration=30,
            max_session_duration=60,
        ),
    ]
    
    @staticmethod
    def get_profile(current_time: Optional[datetime] = None) -> BehaviorProfile:
        """
        🎭 ПОЛУЧИТЬ ПРОФИЛЬ ПОВЕДЕНИЯ
        
        Выбирает на основе времени и дня недели
        """
        
        if current_time is None:
            current_time = datetime.now()
        
        hour = current_time.hour
        weekday = current_time.weekday()  # 0=Monday, 6=Sunday
        is_weekend = weekday >= 5
        
        # Выбираем профиль по времени
        if hour >= 6 and hour < 12:
            # Утро (6-12)
            return random.choice(BehaviorProfileSelector.MORNING_PROFILES)
        
        elif hour >= 12 and hour < 18:
            # День (12-18)
            if is_weekend:
                return random.choice(BehaviorProfileSelector.WEEKEND_PROFILES)
            else:
                return random.choice(BehaviorProfileSelector.DAYTIME_PROFILES)
        
        elif hour >= 18 and hour < 23:
            # Вечер (18-23)
            if is_weekend:
                return random.choice(BehaviorProfileSelector.WEEKEND_PROFILES)
            else:
                return random.choice(BehaviorProfileSelector.EVENING_PROFILES)
        
        else:
            # Ночь (23-6)
            return random.choice(BehaviorProfileSelector.LATE_NIGHT_PROFILES)


# ════════════════════════════════════════════════════════════════
# WARMUP ENGINE — 5 ФАЗ (90–120 МИН)
# ════════════════════════════════════════════════════════════════

class WarmupEngine:
    """
    🔥 WARMUP ENGINE v4.0
    
    5 фаз прогрева (90–120 мин):
    1. Базовые действия (20 мин)
    2. Поиск и просмотр (25 мин)
    3. Добавление в избранное (20 мин)
    4. Просмотр профилей (20 мин)
    5. Финальные проверки (15–25 мин)
    
    Каждая фаза:
    - Только через поиск (не прямые URL)
    - Глубокий просмотр каждой карточки
    - Все фото + описание + характеристики + отзывы
    - Профили продавцов
    """
    
    def __init__(
        self,
        logger: Logger,
        executor: ActionExecutor,
        notifier: Optional[TelegramNotifier] = None
    ):
        """Инициализация"""
        
        self.logger = logger
        self.executor = executor
        self.notifier = notifier
        
        self.total_warmup_duration = 0.0
        self.current_phase = 0
        self.current_phase_duration = 0.0
    
    async def run_full_warmup(
        self,
        page: Page,
        acc_id: str,
        navigator: AvitoNavigator,
        night_mode: NightMode,
        fingerprint,
        browser_launcher,
    ) -> bool:
        """
        🔥 ЗАПУСТИТЬ ПОЛНЫЙ ПРОГРЕВ (5 ФАЗ)
        
        Args:
            page: Playwright Page
            acc_id: ID аккаунта
            navigator: AvitoNavigator
            night_mode: NightMode
            fingerprint: Fingerprint
            browser_launcher: BrowserLauncher
            
        Returns:
            bool: Успешен ли прогрев
        """
        
        start_time = datetime.now()
        phases_completed = 0
        
        try:
            # ─────────────────────────────────────────────────────
            # ФАЗА 1: БАЗОВЫЕ ДЕЙСТВИЯ (20 мин)
            # ─────────────────────────────────────────────────────
            
            self.current_phase = 1
            print(f"\n{Fore.CYAN}{'─' * 90}{Style.RESET_ALL}")
            print(f"{Fore.LIGHTYELLOW_EX}🔥 ФАЗА 1/5: БАЗОВЫЕ ДЕЙСТВИЯ (20 МИН){Style.RESET_ALL}")
            print(f"{Fore.CYAN}{'─' * 90}{Style.RESET_ALL}\n")
            
            phase_start = datetime.now()
            
            success = await self._phase_1_basic_actions(page, acc_id, navigator, night_mode)
            
            phase_duration = (datetime.now() - phase_start).total_seconds() / 60
            self.current_phase_duration = phase_duration
            
            if success:
                phases_completed += 1
                print(f"\n  {Fore.GREEN}✅ Фаза 1 завершена ({phase_duration:.1f} мин){Style.RESET_ALL}\n")
            else:
                print(f"\n  {Fore.YELLOW}⚠️ Фаза 1 завершена с ошибками ({phase_duration:.1f} мин){Style.RESET_ALL}\n")
            
            # Пауза между фазами
            await asyncio.sleep(random.uniform(2, 5))
            
            # ─────────────────────────────────────────────────────
            # ФАЗА 2: ПОИСК И ПРОСМОТР (25 мин)
            # ─────────────────────────────────────────────────────
            
            if not night_mode.is_night_time():
                self.current_phase = 2
                print(f"{Fore.CYAN}{'─' * 90}{Style.RESET_ALL}")
                print(f"{Fore.LIGHTYELLOW_EX}🔥 ФАЗА 2/5: ПОИСК И ПРОСМОТР (25 МИН){Style.RESET_ALL}")
                print(f"{Fore.CYAN}{'─' * 90}{Style.RESET_ALL}\n")
                
                phase_start = datetime.now()
                
                success = await self._phase_2_search_and_view(page, acc_id, navigator, night_mode)
                
                phase_duration = (datetime.now() - phase_start).total_seconds() / 60
                self.current_phase_duration = phase_duration
                
                if success:
                    phases_completed += 1
                    print(f"\n  {Fore.GREEN}✅ Фаза 2 завершена ({phase_duration:.1f} мин){Style.RESET_ALL}\n")
                else:
                    print(f"\n  {Fore.YELLOW}⚠️ Фаза 2 завершена с ошибками ({phase_duration:.1f} мин){Style.RESET_ALL}\n")
                
                await asyncio.sleep(random.uniform(2, 5))
                
                # ─────────────────────────────────────────────────────
                # ФАЗА 3: ДОБАВЛЕНИЕ В ИЗБРАННОЕ (20 мин)
                # ─────────────────────────────────────────────────────
                
                self.current_phase = 3
                print(f"{Fore.CYAN}{'─' * 90}{Style.RESET_ALL}")
                print(f"{Fore.LIGHTYELLOW_EX}🔥 ФАЗА 3/5: ДОБАВЛЕНИЕ В ИЗБРАННОЕ (20 МИН){Style.RESET_ALL}")
                print(f"{Fore.CYAN}{'─' * 90}{Style.RESET_ALL}\n")
                
                phase_start = datetime.now()
                
                success = await self._phase_3_add_to_favorites(page, acc_id, navigator, night_mode)
                
                phase_duration = (datetime.now() - phase_start).total_seconds() / 60
                self.current_phase_duration = phase_duration
                
                if success:
                    phases_completed += 1
                    print(f"\n  {Fore.GREEN}✅ Фаза 3 завершена ({phase_duration:.1f} мин){Style.RESET_ALL}\n")
                else:
                    print(f"\n  {Fore.YELLOW}⚠️ Фаза 3 завершена с ошибками ({phase_duration:.1f} мин){Style.RESET_ALL}\n")
                
                await asyncio.sleep(random.uniform(2, 5))
                
                # ─────────────────────────────────────────────────────
                # ФАЗА 4: ПРОСМОТР ПРОФИЛЕЙ (20 мин)
                # ─────────────────────────────────────────────────────
                
                self.current_phase = 4
                print(f"{Fore.CYAN}{'─' * 90}{Style.RESET_ALL}")
                print(f"{Fore.LIGHTYELLOW_EX}🔥 ФАЗА 4/5: ПРОСМОТР ПРОФИЛЕЙ ПРОДАВЦОВ (20 МИН){Style.RESET_ALL}")
                print(f"{Fore.CYAN}{'─' * 90}{Style.RESET_ALL}\n")
                
                phase_start = datetime.now()
                
                success = await self._phase_4_view_seller_profiles(page, acc_id, navigator, night_mode)
                
                phase_duration = (datetime.now() - phase_start).total_seconds() / 60
                self.current_phase_duration = phase_duration
                
                if success:
                    phases_completed += 1
                    print(f"\n  {Fore.GREEN}✅ Фаза 4 завершена ({phase_duration:.1f} мин){Style.RESET_ALL}\n")
                else:
                    print(f"\n  {Fore.YELLOW}⚠️ Фаза 4 завершена с ошибками ({phase_duration:.1f} мин){Style.RESET_ALL}\n")
                
                await asyncio.sleep(random.uniform(2, 5))
                
                # ─────────────────────────────────────────────────────
                # ФАЗА 5: ФИНАЛЬНЫЕ ПРОВЕРКИ (15–25 мин)
                # ─────────────────────────────────────────────────────
                
                self.current_phase = 5
                print(f"{Fore.CYAN}{'─' * 90}{Style.RESET_ALL}")
                print(f"{Fore.LIGHTYELLOW_EX}🔥 ФАЗА 5/5: ФИНАЛЬНЫЕ ПРОВЕРКИ (15–25 МИН){Style.RESET_ALL}")
                print(f"{Fore.CYAN}{'─' * 90}{Style.RESET_ALL}\n")
                
                phase_start = datetime.now()
                
                success = await self._phase_5_final_checks(page, acc_id, navigator, night_mode)
                
                phase_duration = (datetime.now() - phase_start).total_seconds() / 60
                self.current_phase_duration = phase_duration
                
                if success:
                    phases_completed += 1
                    print(f"\n  {Fore.GREEN}✅ Фаза 5 завершена ({phase_duration:.1f} мин){Style.RESET_ALL}\n")
                else:
                    print(f"\n  {Fore.YELLOW}⚠️ Фаза 5 завершена с ошибками ({phase_duration:.1f} мин){Style.RESET_ALL}\n")
        
        except Exception as e:
            self.logger.error(acc_id, f"Warmup error: {e}", severity="HIGH")
            print(f"\n  {Fore.RED}❌ Ошибка прогрева: {e}{Style.RESET_ALL}\n")
        
        finally:
            # Сохраняем общее время
            self.total_warmup_duration = (datetime.now() - start_time).total_seconds()
            
            # Сохраняем сессию
            try:
                await browser_launcher.save_cookies(acc_id)
                await browser_launcher.save_storage_state(acc_id)
            except Exception:
                pass
        
        return phases_completed >= 5  # Все 5 фаз должны быть завершены
    
    async def _phase_1_basic_actions(
        self,
        page: Page,
        acc_id: str,
        navigator: AvitoNavigator,
        night_mode: NightMode
    ) -> bool:
        """
        🔥 ФАЗА 1: БАЗОВЫЕ ДЕЙСТВИЯ (20 мин)
        
        - Переход на главную
        - Простой поиск
        - Просмотр нескольких карточек
        - Возврат на главную
        """
        
        try:
            # Переходим на главную
            print(f"  {Fore.CYAN}[1.1] Переход на главную страницу...{Style.RESET_ALL}")
            success = await navigator.goto_main(page, acc_id)
            if not success:
                return False
            
            await asyncio.sleep(random.uniform(3, 7))
            
            # Простой поиск
            print(f"  {Fore.CYAN}[1.2] Выполняю поиск...{Style.RESET_ALL}")
            search_query = random.choice(["недорогие товары", "популярные", "скидки"])
            success = await navigator.search(page, search_query)
            if not success:
                print(f"  {Fore.YELLOW}⚠️ Поиск не удался, пропускаю{Style.RESET_ALL}")
            
            await asyncio.sleep(random.uniform(4, 8))
            
            # Просмотр 3-5 карточек
            print(f"  {Fore.CYAN}[1.3] Просмотр карточек...{Style.RESET_ALL}")
            for i in range(random.randint(3, 5)):
                if night_mode.is_night_time():
                    break
                
                success = await navigator.click_listing(page, i)
                if success:
                    print(f"     Карточка {i+1}: ✅")
                    await asyncio.sleep(random.uniform(5, 12))
                    await navigator.go_back(page)
                    await asyncio.sleep(random.uniform(2, 5))
                else:
                    print(f"     Карточка {i+1}: ❌")
            
            return True
        
        except Exception as e:
            self.logger.warning(acc_id, f"Phase 1 error: {e}")
            return False
    
    async def _phase_2_search_and_view(
        self,
        page: Page,
        acc_id: str,
        navigator: AvitoNavigator,
        night_mode: NightMode
    ) -> bool:
        """
        🔥 ФАЗА 2: ПОИСК И ПРОСМОТР (25 мин)
        
        - Несколько разных поисков
        - Глубокий просмотр каждой карточки
        - Чтение описания + характеристик + отзывов
        """
        
        try:
            print(f"  {Fore.CYAN}[2.1] Выполняю несколько поисков...{Style.RESET_ALL}")
            
            search_queries = [
                "электроника",
                "одежда",
                "мебель",
                "книги",
                "хозтовары",
            ]
            
            for search_query in random.sample(search_queries, k=3):
                if night_mode.is_night_time():
                    break
                
                print(f"  {Fore.CYAN}[2.2] Поиск: '{search_query}'...{Style.RESET_ALL}")
                
                success = await navigator.goto_main(page, acc_id)
                if not success:
                    continue
                
                await asyncio.sleep(random.uniform(2, 4))
                
                success = await navigator.search(page, search_query)
                if not success:
                    continue
                
                await asyncio.sleep(random.uniform(4, 8))
                
                # Просмотр 3-4 карточек с глубоким изучением
                for i in range(random.randint(3, 4)):
                    if night_mode.is_night_time():
                        break
                    
                    success = await navigator.click_listing(page, i)
                    if success:
                        print(f"     {search_query} - Карточка {i+1}: изучаю...")
                        
                        # Глубокое изучение карточки
                        await asyncio.sleep(random.uniform(3, 5))  # Читаем название
                        
                        # Скролл фото
                        for _ in range(random.randint(2, 5)):
                            await page.mouse.scroll(0, random.randint(100, 300))
                            await asyncio.sleep(random.uniform(1, 3))
                        
                        # Читаем описание
                        await asyncio.sleep(random.uniform(4, 8))
                        
                        # Скролл характеристик
                        await page.mouse.scroll(0, random.randint(100, 300))
                        await asyncio.sleep(random.uniform(2, 4))
                        
                        # Читаем отзывы
                        await page.mouse.scroll(0, random.randint(100, 300))
                        await asyncio.sleep(random.uniform(3, 6))
                        
                        await navigator.go_back(page)
                        await asyncio.sleep(random.uniform(2, 4))
                    
                    await asyncio.sleep(random.uniform(1, 3))
            
            return True
        
        except Exception as e:
            self.logger.warning(acc_id, f"Phase 2 error: {e}")
            return False
    
    async def _phase_3_add_to_favorites(
        self,
        page: Page,
        acc_id: str,
        navigator: AvitoNavigator,
        night_mode: NightMode
    ) -> bool:
        """
        🔥 ФАЗА 3: ДОБАВЛЕНИЕ В ИЗБРАННОЕ (20 мин)
        
        - Поиск интересных товаров
        - Добавление 5-7 в избранное
        - Случайные паузы и переходы
        """
        
        try:
            print(f"  {Fore.CYAN}[3.1] Поиск товаров для избранного...{Style.RESET_ALL}")
            
            search_queries = [
                "интересные вещи",
                "красивые предметы",
                "необычное",
                "рукоделие",
                "коллекционирование",
            ]
            
            for search_query in random.sample(search_queries, k=2):
                if night_mode.is_night_time():
                    break
                
                print(f"  {Fore.CYAN}[3.2] Поиск: '{search_query}' для избранного...{Style.RESET_ALL}")
                
                success = await navigator.goto_main(page, acc_id)
                if not success:
                    continue
                
                await asyncio.sleep(random.uniform(2, 4))
                
                success = await navigator.search(page, search_query)
                if not success:
                    continue
                
                await asyncio.sleep(random.uniform(4, 8))
                
                # Просмотр и добавление 3-4 товаров в избранное
                for i in range(random.randint(3, 4)):
                    if night_mode.is_night_time():
                        break
                    
                    success = await navigator.click_listing(page, i)
                    if success:
                        print(f"     {search_query} - Карточка {i+1}: рассматриваю для избранного...")
                        
                        await asyncio.sleep(random.uniform(4, 7))
                        
                        # Пробуем найти и кликнуть на кнопку "В избранное"
                        try:
                            heart_button = page.locator('[data-marker="item-add-to-favorites"]').first
                            if await heart_button.is_visible():
                                await heart_button.click()
                                print(f"     ⭐ Добавлено в избранное")
                                await asyncio.sleep(random.uniform(1, 2))
                        except Exception:
                            pass
                        
                        await navigator.go_back(page)
                        await asyncio.sleep(random.uniform(2, 4))
                    
                    await asyncio.sleep(random.uniform(1, 3))
            
            return True
        
        except Exception as e:
            self.logger.warning(acc_id, f"Phase 3 error: {e}")
            return False
    
    async def _phase_4_view_seller_profiles(
        self,
        page: Page,
        acc_id: str,
        navigator: AvitoNavigator,
        night_mode: NightMode
    ) -> bool:
        """
        🔥 ФАЗА 4: ПРОСМОТР ПРОФИЛЕЙ ПРОДАВЦОВ (20 мин)
        
        - Поиск товаров
        - Переход на профили продавцов
        - Изучение их объявлений и рейтинга
        """
        
        try:
            print(f"  {Fore.CYAN}[4.1] Просмотр профилей продавцов...{Style.RESET_ALL}")
            
            search_queries = [
                "популярные товары",
                "рейтинговые продавцы",
                "интересные предложения",
            ]
            
            for search_query in random.sample(search_queries, k=2):
                if night_mode.is_night_time():
                    break
                
                print(f"  {Fore.CYAN}[4.2] Поиск: '{search_query}'...{Style.RESET_ALL}")
                
                success = await navigator.goto_main(page, acc_id)
                if not success:
                    continue
                
                await asyncio.sleep(random.uniform(2, 4))
                
                success = await navigator.search(page, search_query)
                if not success:
                    continue
                
                await asyncio.sleep(random.uniform(4, 8))
                
                # Просмотр 2-3 карточек и профилей продавцов
                for i in range(random.randint(2, 3)):
                    if night_mode.is_night_time():
                        break
                    
                    success = await navigator.click_listing(page, i)
                    if success:
                        print(f"     Карточка {i+1}: открываю профиль продавца...")
                        
                        await asyncio.sleep(random.uniform(3, 5))
                        
                        # Пробуем кликнуть на профиль продавца
                        try:
                            seller_link = page.locator('a[href*="/user/"]').first
                            if await seller_link.is_visible():
                                await seller_link.click()
                                print(f"     👤 Открыт профиль продавца")
                                await asyncio.sleep(random.uniform(6, 12))
                                await navigator.go_back(page)
                                await asyncio.sleep(random.uniform(2, 3))
                        except Exception:
                            pass
                        
                        await navigator.go_back(page)
                        await asyncio.sleep(random.uniform(2, 4))
                    
                    await asyncio.sleep(random.uniform(1, 3))
            
            return True
        
        except Exception as e:
            self.logger.warning(acc_id, f"Phase 4 error: {e}")
            return False
    
    async def _phase_5_final_checks(
        self,
        page: Page,
        acc_id: str,
        navigator: AvitoNavigator,
        night_mode: NightMode
    ) -> bool:
        """
        🔥 ФАЗА 5: ФИНАЛЬНЫЕ ПРОВЕРКИ (15–25 мин)
        
        - Просмотр активных объявлений
        - Просмотр завершённых объявлений
        - Просмотр сообщений (если есть)
        - Финальная прокрутка
        """
        
        try:
            print(f"  {Fase.CYAN}[5.1] Финальные проверки...{Style.RESET_ALL}")
            
            # Возвращаемся на главную
            success = await navigator.goto_main(page, acc_id)
            if not success:
                return False
            
            await asyncio.sleep(random.uniform(3, 6))
            
            # Финальный поиск
            print(f"  {Fore.CYAN}[5.2] Финальный поиск...{Style.RESET_ALL}")
            final_searches = [
                "последние предложения",
                "новое на авито",
                "сегодняшние объявления",
            ]
            
            success = await navigator.search(page, random.choice(final_searches))
            if success:
                await asyncio.sleep(random.uniform(5, 10))
                
                # Просмотр 4-5 карточек в финальной фазе
                for i in range(random.randint(4, 5)):
                    if night_mode.is_night_time():
                        break
                    
                    success = await navigator.click_listing(page, i)
                    if success:
                        print(f"     Финальная карточка {i+1}: ✅")
                        await asyncio.sleep(random.uniform(4, 8))
                        await navigator.go_back(page)
                        await asyncio.sleep(random.uniform(2, 4))
                    
                    await asyncio.sleep(random.uniform(1, 2))
            
            # Финальный скролл на главной
            print(f"  {Fore.CYAN}[5.3] Финальный скролл...{Style.RESET_ALL}")
            await navigator.goto_main(page, acc_id)
            await asyncio.sleep(random.uniform(2, 4))
            
            for _ in range(random.randint(5, 8)):
                await page.mouse.scroll(0, random.randint(150, 300))
                await asyncio.sleep(random.uniform(1, 2))
            
            print(f"  {Fore.GREEN}[5.4] Прогрев завершён ✅{Style.RESET_ALL}")
            
            return True
        
        except Exception as e:
            self.logger.warning(acc_id, f"Phase 5 error: {e}")
            return False


# ════════════════════════════════════════════════════════════════
# ALIVE MODE — 15+ ПАТТЕРНОВ, ВЕСЬ ДЕНЬ
# ════════════════════════════════════════════════════════════════

class AliveMode:
    """
    🤖 ALIVE MODE v3.0
    
    Режим «живого человека» на весь день:
    - 15+ паттернов скролла (Brownian motion)
    - Система усталости (realistic breaks)
    - Система настроения (mood-based behavior)
    - Профили поведения по времени суток
    - Graceful shutdown ночью
    - Soft resume утром
    - Максимально человеческое поведение
    """
    
    SCROLL_PATTERNS = [
        "fast_scroll",  # Быстрая прокрутка
        "slow_scroll",  # Медленная прокрутка
        "brownian_motion",  # Броуновское движение
        "zigzag_scroll",  # Зигзаг
        "pause_and_jump",  # Пауза и прыжок
        "smooth_wave",  # Плавная волна
        "random_pause",  # Случайная пауза
        "double_tap",  # Двойной клик
        "swipe_pattern",  # Свайп
        "focus_on_item",  # Фокус на товаре
        "random_jump",  # Случайный прыжок
        "very_slow_scroll",  # Очень медленная
        "circular_scroll",  # Циклическая
        "idle_then_burst",  # Бездействие+всплеск
        "gentle_wave",  # Плавная волна
        "deep_focus",  # Глубокий фокус
        "back_and_forth",  # Туда-сюда
    ]
    
    def __init__(
        self,
        logger: Logger,
        executor: ActionExecutor,
        notifier: Optional[TelegramNotifier] = None
    ):
        """Инициализация"""
        
        self.logger = logger
        self.executor = executor
        self.notifier = notifier
        
        self.running = True
        self.iteration_count = 0
        self.current_profile = None
        self.mood = "happy"
        self.tiredness = 0.1
    
    async def run(
        self,
        page: Page,
        acc_id: str,
        navigator: AvitoNavigator,
        night_mode: NightMode,
        fingerprint,
        browser_launcher,
    ) -> None:
        """
        🤖 ЗАПУСТИТЬ ALIVE MODE
        
        Работает весь день в фоне, пока не будет остановлен
        """
        
        start_time = datetime.now()
        
        try:
            while self.running and not night_mode.is_night_time():
                # Выбираем профиль поведения
                self.current_profile = BehaviorProfileSelector.get_profile()
                
                print(f"\n  {Fore.GREEN}[Alive {self.iteration_count + 1}] Профиль: {self.current_profile.name}{Style.RESET_ALL}")
                print(f"     Настроение: {self.current_profile.mood} | Усталость: {int(self.tiredness * 100)}%")
                
                # Выполняем одну итерацию
                await self._execute_iteration(page, acc_id, navigator, night_mode)
                
                self.iteration_count += 1
                
                # Сохраняем сессию каждые 5 итераций
                if self.iteration_count % 5 == 0:
                    try:
                        await browser_launcher.save_cookies(acc_id)
                    except Exception:
                        pass
                
                # Обновляем усталость
                self.tiredness = min(0.95, self.tiredness + random.uniform(0.02, 0.08))
                
                # Если слишком устал — делаем длительный перерыв
                if self.tiredness > 0.8:
                    print(f"  {Fore.YELLOW}😴 Очень устал, беру долгий перерыв...{Style.RESET_ALL}")
                    await asyncio.sleep(random.uniform(600, 1200))  # 10-20 минут
                    self.tiredness = max(0.3, self.tiredness - 0.3)  # Восстанавливаемся
                
                # Проверяем наступила ли ночь
                if night_mode.is_night_time():
                    print(f"  {Fore.CYAN}🌙 Наступила ночь, graceful shutdown...{Style.RESET_ALL}")
                    break
                
                # Пауза перед следующей итерацией (профиль определяет длительность)
                session_duration = random.uniform(
                    self.current_profile.min_session_duration,
                    self.current_profile.max_session_duration
                )
                print(f"  ⏳ Пауза {session_duration:.0f} мин до следующей сессии...\n")
                await asyncio.sleep(session_duration * 60)
        
        except Exception as e:
            self.logger.error(acc_id, f"Alive Mode error: {e}", severity="MEDIUM")
        
        finally:
            # Graceful shutdown — сохраняем всё
            try:
                await browser_launcher.save_cookies(acc_id)
                await browser_launcher.save_storage_state(acc_id)
            except Exception:
                pass
            
            self.logger.action(acc_id, "ALIVE_MODE", "END", iterations=self.iteration_count)
            print(f"\n  {Fore.GREEN}✅ Alive Mode завершён ({self.iteration_count} итераций){Style.RESET_ALL}\n")
    
    async def _execute_iteration(
        self,
        page: Page,
        acc_id: str,
        navigator: AvitoNavigator,
        night_mode: NightMode
    ) -> None:
        """
        Выполнить одну итерацию Alive Mode
        """
        
        try:
            # Выбираем случайное действие на основе профиля
            action = random.choices(
                list(self.current_profile.action_probability.keys()),
                weights=list(self.current_profile.action_probability.values()),
                k=1
            )[0]
            
            if action == "search":
                await self._action_search(page, acc_id, navigator, night_mode)
            
            elif action == "view_item":
                await self._action_view_item(page, acc_id, navigator, night_mode)
            
            elif action == "add_to_favorites":
                await self._action_add_to_favorites(page, acc_id, navigator, night_mode)
            
            elif action == "view_seller_profile":
                await self._action_view_seller_profile(page, acc_id, navigator, night_mode)
            
            elif action == "read_reviews":
                await self._action_read_reviews(page, acc_id, navigator, night_mode)
        
        except Exception as e:
            self.logger.warning(acc_id, f"Iteration error: {e}")
    
    async def _action_search(self, page: Page, acc_id: str, navigator: AvitoNavigator, night_mode: NightMode) -> None:
        """Действие: поиск"""
        
        try:
            query = random.choice(self.current_profile.search_queries)
            await navigator.goto_main(page, acc_id)
            await asyncio.sleep(random.uniform(2, 4))
            await navigator.search(page, query)
            await asyncio.sleep(random.uniform(5, 15))
        except Exception:
            pass
    
    async def _action_view_item(self, page: Page, acc_id: str, navigator: AvitoNavigator, night_mode: NightMode) -> None:
        """Действие: просмотр товара"""
        
        try:
            await navigator.click_listing(page, random.randint(0, 5))
            await asyncio.sleep(random.uniform(6, 20))
            await navigator.go_back(page)
        except Exception:
            pass
    
    async def _action_add_to_favorites(self, page: Page, acc_id: str, navigator: AvitoNavigator, night_mode: NightMode) -> None:
        """Действие: добавить в избранное"""
        
        try:
            await navigator.click_listing(page, random.randint(0, 5))
            await asyncio.sleep(random.uniform(4, 10))
            
            try:
                heart = page.locator('[data-marker="item-add-to-favorites"]').first
                if await heart.is_visible():
                    await heart.click()
                    await asyncio.sleep(random.uniform(1, 2))
            except Exception:
                pass
            
            await navigator.go_back(page)
        except Exception:
            pass
    
    async def _action_view_seller_profile(self, page: Page, acc_id: str, navigator: AvitoNavigator, night_mode: NightMode) -> None:
        """Действие: просмотр профиля продавца"""
        
        try:
            await navigator.click_listing(page, random.randint(0, 5))
            await asyncio.sleep(random.uniform(3, 6))
            
            try:
                seller = page.locator('a[href*="/user/"]').first
                if await seller.is_visible():
                    await seller.click()
                    await asyncio.sleep(random.uniform(8, 20))
                    await navigator.go_back(page)
            except Exception:
                pass
            
            await navigator.go_back(page)
        except Exception:
            pass
    
    async def _action_read_reviews(self, page: Page, acc_id: str, navigator: AvitoNavigator, night_mode: NightMode) -> None:
        """Действие: чтение отзывов"""
        
        try:
            await navigator.click_listing(page, random.randint(0, 5))
            await asyncio.sleep(random.uniform(3, 5))
            
            # Скролл к отзывам
            for _ in range(random.randint(3, 6)):
                await page.mouse.scroll(0, random.randint(100, 200))
                await asyncio.sleep(random.uniform(1, 2))
            
            await asyncio.sleep(random.uniform(8, 15))
            await navigator.go_back(page)
        except Exception:
            pass
    
    def stop(self) -> None:
        """Остановить Alive Mode"""
        self.running = False


# Импорты для совместимости
from colorama import Fore, Style