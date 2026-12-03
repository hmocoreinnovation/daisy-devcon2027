# -*- coding: utf-8 -*-
"""
HMO Warehouse 3.0 - Servicio de Análisis Inteligente de Planos con OpenAI Vision / LLM
Permite conectar con la API de OpenAI (gpt-4o / gpt-4o-mini) para la interpretación,
lectura arquitectónica avanzada y extracción de datos de planos PDF.
"""

import os
import json
import base64
import urllib.request
import urllib.error
from typing import Dict, Any, Optional, List


def load_env_file(filepath: Optional[str] = None):
    """Carga variables desde el archivo .env si existe."""
    if filepath is None:
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        filepath = os.path.join(base_dir, ".env")
    if os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip().strip("'\"")
                    if key and not os.environ.get(key):
                        os.environ[key] = val


from src.services.openai_prompts import OPENAI_BIM_SYSTEM_PROMPT, build_plan_set_user_prompt


class OpenAiPlanService:
    """Cliente para análisis multimodal de planos con OpenAI."""

    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-4o"):
        load_env_file()
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "").strip()
        self.model = os.environ.get("OPENAI_MODEL", model).strip()
        self.endpoint = "https://api.openai.com/v1/chat/completions"

    @property
    def is_configured(self) -> bool:
        """Indica si existe una clave de API configurada."""
        return bool(self.api_key and len(self.api_key) > 10)

    def analyze_plan_set(self, plan_documents_text: Dict[str, str]) -> Dict[str, Any]:
        """
        Envía un set completo de planos (planta, cortes, fachadas, cubierta) a OpenAI
        para que los concilie y genere la estructura completa de modelado BIM.
        """
        user_prompt = build_plan_set_user_prompt(plan_documents_text)
        return self._send_completion(OPENAI_BIM_SYSTEM_PROMPT, user_prompt)

    def analyze_plan_text(self, extracted_text: str, sheet_title: str = "") -> Dict[str, Any]:
        """
        Envía el texto extraído y metadatos del plano a OpenAI para que
        estructure los ejes, niveles y parámetros de modelado BIM en JSON.
        """
        user_prompt = f"Lámina: {sheet_title}\n\nContenido extraído del plano:\n{extracted_text[:15000]}"
        return self._send_completion(OPENAI_BIM_SYSTEM_PROMPT, user_prompt)

    def _send_completion(self, system_prompt: str, user_content: str) -> Dict[str, Any]:
        """Ejecuta la llamada HTTP a la API de OpenAI."""
        if not self.is_configured:
            return {
                "status": "error",
                "message": "OPENAI_API_KEY no configurada. Agregue su API Key en el archivo .env"
            }

        payload = {
            "model": self.model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            "temperature": 0.1
        }

        try:
            req_data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                self.endpoint,
                data=req_data,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_key}"
                }
            )
            with urllib.request.urlopen(req, timeout=45) as response:
                res_body = response.read().decode("utf-8")
                res_json = json.loads(res_body)
                content_str = res_json["choices"][0]["message"]["content"]
                parsed = json.loads(content_str)
                parsed["status"] = "success"
                parsed["provider"] = "OpenAI"
                parsed["model"] = self.model
                return parsed

        except urllib.error.HTTPError as e:
            err_msg = e.read().decode("utf-8")
            return {
                "status": "error",
                "message": f"Error HTTP {e.code} de OpenAI: {err_msg}"
            }
        except Exception as e:
            return {
                "status": "error",
                "message": f"Error conectando con OpenAI: {str(e)}"
            }

