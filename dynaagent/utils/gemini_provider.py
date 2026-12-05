import os
import logging
from typing import Optional, Dict, Any, List
from dynaagent.utils.config import settings

logger = logging.getLogger("dynaagent.gemini_provider")

class GeminiProvider:
    """
    Official Google Gemini API Integration Provider using google-genai and google-generativeai SDKs.
    Executes reasoning, planning, task decomposition, worker agents, and synthesis calls.
    """
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.GEMINI_API_KEY
        self.model_name = getattr(settings, "DEFAULT_GEMINI_MODEL", "gemini-2.5-flash")
        self._genai_client = None
        self._legacy_genai = None

        if self.api_key and self.api_key != "your_gemini_api_key_here":
            self._init_sdk()

    def _init_sdk(self):
        try:
            from google import genai
            self._genai_client = genai.Client(api_key=self.api_key)
            logger.info("Initialized Google GenAI SDK Client successfully.")
        except Exception as e:
            logger.warning("google-genai Client init warning: %s. Trying google.generativeai fallback...", e)
            try:
                import google.generativeai as genai_legacy
                genai_legacy.configure(api_key=self.api_key)
                self._legacy_genai = genai_legacy
                logger.info("Initialized google.generativeai fallback SDK successfully.")
            except Exception as ex:
                logger.error("Failed to initialize Google Gemini SDK: %s", ex)

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key != "your_gemini_api_key_here")

    def generate(self, prompt: str, system_instruction: Optional[str] = None, model: Optional[str] = None) -> str:
        """
        Generates content synchronously using Google Gemini API.
        """
        if not self.is_configured():
            raise RuntimeError(
                "Gemini API key is not configured. Please set GEMINI_API_KEY in your .env file."
            )

        target_model = model or self.model_name
        candidate_models = [target_model]
        for fallback_m in ["gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-flash-latest", "gemini-3.5-flash", "gemini-3.7-flash", "gemini-3.8-flash"]:
            if fallback_m not in candidate_models:
                candidate_models.append(fallback_m)
        
        import time
        import random
        import re
        last_error = None
        for m_idx, m in enumerate(candidate_models):
            for attempt in range(4):
                if self._genai_client:
                    try:
                        full_prompt = f"{system_instruction}\n\n{prompt}" if system_instruction else prompt
                        response = self._genai_client.models.generate_content(
                            model=m,
                            contents=full_prompt
                        )
                        return response.text or ""
                    except Exception as e:
                        last_error = e
                        err_str = str(e)
                        if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "503" in err_str:
                            delay_match = re.search(r'retry in ([\d\.]+)s', err_str, re.IGNORECASE) or re.search(r'retryDelay[\':\s]+([\d\.]+)', err_str, re.IGNORECASE)
                            wait_sec = float(delay_match.group(1)) if delay_match else 10.0
                            if wait_sec > 5.0 and attempt == 0 and m_idx < len(candidate_models) - 1:
                                logger.warning("Gemini API rate limit for %s (delay %.1fs). Switching to candidate model fallback...", m, wait_sec)
                                break
                            wait_sec = wait_sec + random.uniform(0.5, 1.5)
                            logger.warning("Gemini API rate limit for %s (attempt %d/4). Sleeping %.1fs for quota window reset...", m, attempt + 1, wait_sec)
                            time.sleep(wait_sec)
                            continue
                        logger.warning("Google GenAI API call with model %s failed: %s. Trying candidate fallback...", m, e)
                        break

                elif self._legacy_genai:
                    try:
                        model_inst = self._legacy_genai.GenerativeModel(
                            model_name=m,
                            system_instruction=system_instruction
                        )
                        response = model_inst.generate_content(prompt)
                        return response.text or ""
                    except Exception as e:
                        last_error = e
                        err_str = str(e)
                        if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "503" in err_str:
                            delay_match = re.search(r'retry in ([\d\.]+)s', err_str, re.IGNORECASE) or re.search(r'retryDelay[\':\s]+([\d\.]+)', err_str, re.IGNORECASE)
                            wait_sec = float(delay_match.group(1)) if delay_match else 10.0
                            if wait_sec > 5.0 and attempt == 0 and m_idx < len(candidate_models) - 1:
                                logger.warning("Gemini API rate limit for %s (delay %.1fs). Switching to candidate model fallback...", m, wait_sec)
                                break
                            wait_sec = wait_sec + random.uniform(0.5, 1.5)
                            logger.warning("Gemini API rate limit for %s (attempt %d/4). Sleeping %.1fs for quota window reset...", m, attempt + 1, wait_sec)
                            time.sleep(wait_sec)
                            continue
                        logger.warning("google.generativeai API call with model %s failed: %s. Trying candidate fallback...", m, e)
                        break
        
        if last_error:
            raise last_error
        else:
            self._init_sdk()
            if self._genai_client or self._legacy_genai:
                return self.generate(prompt, system_instruction, model)
            raise RuntimeError("Gemini SDK client is uninitialized. Check GEMINI_API_KEY.")

gemini_provider = GeminiProvider()
