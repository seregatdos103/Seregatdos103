# core/avito/login.py
"""
🔐 LOGIN v2.0 — вход на Avito с сохранением куки и сессии
✅ Правильно сохраняет cookies + localStorage + sessionStorage
✅ Использует новые методы goto_main() и goto_login()
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from playwright.async_api import Page
    from core.avito.navigator import AvitoNavigator
    from services.logger import Logger
    from services.notifier import TelegramNotifier
    from core.browser.launcher import BrowserLauncher


async def login_with_session(
    page: Page,
    acc_id: str,
    navigator: AvitoNavigator,
    logger: Logger
) -> bool:
    """
    🔑 ВХОД С СОХРАНЁННОЙ СЕССИЕЙ
    
    ⭐ Куки уже загружены в контекст браузера!
    
    Args:
        page: Playwright Page
        acc_id: ID аккаунта
        navigator: AvitoNavigator
        logger: Logger
        
    Returns:
        bool: Успешна ли авторизация
    """
    
    try:
        logger.info(acc_id, "🔑 Checking saved session...")
        
        # ─────────────────────────────────────────────────────
        # 1. ПЕРЕХОДИМ НА ГЛАВНУЮ
        # ─────────────────────────────────────────────────────
        
        success = await navigator.goto_main(page, acc_id)
        if not success:
            logger.warning(acc_id, "⚠️ Failed to load main page")
            return False
        
        await page.wait_for_load_state("networkidle", timeout=10000)
        await asyncio.sleep(2)
        
        # ─────────────────────────────────────────────────────
        # 2. ПРОВЕРЯЕМ АВТОРИЗАЦИЮ
        # ─────────────────────────────────────────────────────
        
        is_auth = await page.evaluate("""
            () => {
                // Проверяем несколько признаков авторизации
                const profile = document.querySelector('[data-marker="account-menu-button"]');
                const userLink = document.querySelector('a[href*="/user/"]');
                const accountButton = document.querySelector('[data-marker="header/profile"]');
                return !!(profile || userLink || accountButton);
            }
        """)
        
        if is_auth:
            logger.success(acc_id, "✅ Session check: AUTHENTICATED")
            return True
        else:
            logger.warning(acc_id, "⚠️ Session check: NOT AUTHENTICATED")
            return False
    
    except Exception as e:
        logger.warning(acc_id, f"⚠️ Session check failed: {e}")
        return False


async def login_with_sms(
    page: Page,
    acc_id: str,
    phone: str,
    navigator: AvitoNavigator,
    logger: Logger,
    notifier: Optional[TelegramNotifier] = None,
    fingerprint = None,
    launcher: Optional[BrowserLauncher] = None
) -> bool:
    """
    📱 ВХОД ЧЕРЕЗ SMS v2.0
    
    ⭐ После успешного входа сохраняем куки, localStorage и sessionStorage!
    
    Args:
        page: Playwright Page
        acc_id: ID аккаунта
        phone: Номер телефона (+7...)
        navigator: AvitoNavigator
        logger: Logger
        notifier: TelegramNotifier (опционально)
        fingerprint: Fingerprint (опционально)
        launcher: BrowserLauncher для сохранения куки
        
    Returns:
        bool: Успешна ли авторизация
    """
    
    try:
        logger.info(acc_id, f"🔐 Starting SMS login for {phone}")
        
        # ─────────────────────────────────────────────────────
        # 1. ПЕРЕХОДИМ НА LOGIN
        # ─────────────────────────────────────────────────────
        
        success = await navigator.goto_login(page, acc_id)
        if not success:
            logger.error(acc_id, "❌ Failed to load login page", severity="HIGH")
            return False
        
        await page.wait_for_load_state("networkidle", timeout=10000)
        await asyncio.sleep(1)
        
        logger.info(acc_id, "✅ On login page")
        
        # ─────────────────────────────────────────────────────
        # 2. ВВОДИМ НОМЕР ТЕЛЕФОНА
        # ─────────────────────────────────────────────────────
        
        logger.info(acc_id, f"📝 Entering phone: {phone}")
        
        try:
            phone_input = await page.query_selector('input[type="tel"]')
            if phone_input:
                await phone_input.fill(phone)
                await page.wait_for_timeout(500)
                
                # Клик по кнопке продолжить
                continue_btn = await page.query_selector('button[type="submit"]')
                if continue_btn:
                    await continue_btn.click()
                    await page.wait_for_timeout(2000)
            else:
                logger.warning(acc_id, "⚠️ Phone input not found")
                return False
        
        except Exception as e:
            logger.error(acc_id, f"Error entering phone: {e}", severity="MEDIUM")
            return False
        
        logger.info(acc_id, "⏳ Waiting for SMS code...")
        
        # ─────────────────────────────────────────────────────
        # 3. ЖДЁМ СМС КОДА (5 минут максимум)
        # ─────────────────────────────���───────────────────────
        
        logger.warning(acc_id, "🔔 SMS CODE NEEDED — waiting for code input...")
        
        if notifier:
            try:
                await notifier.notify_sms_needed(acc_id, phone)
            except Exception:
                pass
        
        sms_code = None
        max_attempts = 300  # 5 минут
        
        for attempt in range(max_attempts):
            try:
                code_input = await page.query_selector('input[inputmode="numeric"]')
                
                if code_input:
                    code_value = await code_input.input_value()
                    if code_value and len(code_value) == 4:
                        sms_code = code_value
                        logger.success(acc_id, f"✅ SMS code received: {sms_code}")
                        break
                
                if attempt % 10 == 0:
                    logger.info(acc_id, f"⏳ Still waiting for SMS... ({attempt}s)")
                
                await page.wait_for_timeout(1000)
            
            except Exception:
                pass
        
        if not sms_code:
            logger.error(acc_id, "❌ SMS code timeout (5 minutes)", severity="HIGH")
            return False
        
        # ─────────────────────────────────────────────────────
        # 4. ЖДЁМ РЕДИРЕКТА И ПРОВЕРЯЕМ АВТОРИЗАЦИЮ
        # ─────────────────────────────────────────────────────
        
        logger.info(acc_id, "⏳ Verifying login...")
        
        try:
            await page.wait_for_load_state("networkidle", timeout=10000)
            await asyncio.sleep(2)
        except Exception:
            pass
        
        # Проверяем авторизацию
        is_auth = await page.evaluate("""
            () => {
                const profile = document.querySelector('[data-marker="account-menu-button"]');
                const userLink = document.querySelector('a[href*="/user/"]');
                const accountButton = document.querySelector('[data-marker="header/profile"]');
                return !!(profile || userLink || accountButton);
            }
        """)
        
        if not is_auth:
            logger.error(acc_id, "❌ Login verification failed", severity="HIGH")
            return False
        
        logger.success(acc_id, "✅ AUTHENTICATED VIA SMS")
        
        # ─────────────────────────────────────────────────────
        # 5. ⭐⭐⭐ СОХРАНЯЕМ КУКИ + LOCALSTORAGE + SESSIONSTORAGE
        # ─────────────────────────────────────────────────────
        
        if launcher:
            try:
                logger.info(acc_id, "💾 Saving cookies and storage...")
                
                # Сохраняем cookies
                cookies_saved = await launcher.save_cookies(acc_id)
                
                # Сохраняем localStorage и sessionStorage
                storage_saved = await launcher.save_storage_state(acc_id)
                
                if cookies_saved or storage_saved:
                    logger.success(acc_id, "✅ Session saved for future logins (cookies + storage)")
                else:
                    logger.warning(acc_id, "⚠️ Failed to save some session data")
            
            except Exception as e:
                logger.warning(acc_id, f"⚠️ Error saving session: {e}")
        
        # ─────────────────────────────────────────────────────
        # 6. ОТПРАВЛЯЕМ УВЕДОМЛЕНИЕ В TELEGRAM
        # ─────────────────────────────────────────────────────
        
        if notifier:
            try:
                await notifier.notify_login_success(acc_id, phone, "sms")
            except Exception:
                pass
        
        return True
    
    except Exception as e:
        logger.error(acc_id, f"❌ SMS login failed: {e}", severity="HIGH")
        
        if notifier:
            try:
                await notifier.notify_login_failed(acc_id, phone)
            except Exception:
                pass
        
        return False