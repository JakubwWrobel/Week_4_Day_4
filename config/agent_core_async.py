import json
import os
import asyncio
import logging
from pathlib import Path
from dotenv import load_dotenv
from openai import AsyncOpenAI
import re
from config.logger import get_logger

logger = get_logger(__name__)

# Separate logger for token/cost usage – writes to logs/usage.log only
def _get_usage_logger() -> logging.Logger:
    ul = logging.getLogger("usage")
    if ul.handlers:
        return ul
    ul.setLevel(logging.DEBUG)
    logs_path = Path("logs")
    logs_path.mkdir(parents=True, exist_ok=True)
    fh = logging.FileHandler(logs_path / "usage.log", encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s - %(message)s"))
    ul.addHandler(fh)
    ul.propagate = False  # don't bubble up to root / agent.log
    return ul

usage_logger = _get_usage_logger()

# load envs
load_dotenv("/Users/jakubwrobel/AI_DEVS4_ZADANIA/.env")

class OpenRouterAgent:
    def __init__(self, model_name: str = None, system_prompt: str = None):
        # Konfiguracja stanu agenta
        self.model = model_name or os.getenv("MODEL")
        self.session_tokens: dict = {}
        self.messages = []
        
        if system_prompt:
            self.messages.append({"role": "system", "content": system_prompt})

        # UWAGA: base_url to tylko ścieżka główna!
        self.client = AsyncOpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY")
        )

    def _merge_usage(self, target_dic: dict, new_usage: dict):
        for key, value in new_usage.items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                target_dic[key] = target_dic.get(key, 0) + value
            elif isinstance(value, dict):
                if key not in target_dic:
                    target_dic[key] = {}
                self._merge_usage(target_dic[key], value)
            else:
                target_dic[key] = value

    async def run(self, prompt: str = None, tools: list = None, available_functions: dict = None):
        MAX_STEPS = 50
        
        if prompt:
            self.messages.append({"role": "user", "content": prompt})

        logger.info(f"Stepping with model {self.model} (Max Steps: {MAX_STEPS})")

        for i in range(MAX_STEPS):
            try: 
                api_kwargs = {
                    "model": self.model,
                    "messages": self.messages,
                    "max_tokens": 2048
                }
                if tools:
                    api_kwargs["tools"] = tools
                    api_kwargs["tool_choice"] = "auto"
                
                response = await self.client.chat.completions.create(**api_kwargs)
                
                response_dict = response.model_dump()
                usage = response_dict.get("usage", {})
                if usage:
                    self._merge_usage(self.session_tokens, usage)
                    cost = usage.get('cost', 0)
                    usage_logger.debug(
                        f"Step {i+1} | prompt={usage.get('prompt_tokens')} "
                        f"completion={usage.get('completion_tokens')} "
                        f"total={usage.get('total_tokens')} "
                        f"cost=${cost:.6f} "
                    )

                response_message = response.choices[0].message
                content = response_message.content
                
                if content and "<thinking>" in content:
                    thoughts = re.findall(r'<thinking>(.*?)</thinking>', content, re.DOTALL)
                    for thought in thoughts:
                        logger.info(f"🧠 [THOUGHTS]: {thought.strip()}")

                self.messages.append(response_message)

                if response_message.tool_calls:
                    logger.info(f"Krok {i+1} | LLM chce użyć narzędzi: {[t.function.name for t in response_message.tool_calls]}")
                    
                    for tool_call in response_message.tool_calls:
                        func_name = tool_call.function.name
                        func_args = json.loads(tool_call.function.arguments)
                        logger.info(f"Wykonuję lokalne narzędzie: {func_name} z argumentami: {func_args}")

                        # SPECIAL CASE: Message Tool (Pause sub-agent for clarification)
                        if func_name == "message":
                            return {
                                "type": "message",
                                "query": func_args.get("query"),
                                "tool_call_id": tool_call.id
                            }

                        if available_functions and func_name in available_functions:
                            func_to_call = available_functions[func_name]
                            result = await func_to_call(**func_args)
                            
                            self.messages.append({
                                "role": "tool",
                                "tool_call_id": tool_call.id,
                                "name": func_name,
                                "content": json.dumps(result)
                            })
                        else:
                            self.messages.append({
                                "role": "tool",
                                "tool_call_id": tool_call.id,
                                "name": func_name,
                                "content": "Error: Function not found"
                            })
                else:
                    clean_content = re.sub(r'<thinking>.*?</thinking>', '', content or "", flags=re.DOTALL).strip()
                    logger.info(f"Krok {i+1} | LLM Response: {clean_content}")

                    if "{FLG:" in clean_content:
                        logger.info(f"🎯 Flag secured: {clean_content}")
                        return clean_content
                    
                    return clean_content
                    
            except Exception as e:
                logger.error(f"Error calling OpenRouter API at step {i+1}: {e}")
                return f"Error: {e}"
        
        return "Limit kroków osiągnięty."

async def main():
    agent = OpenRouterAgent()
    prompt = "Hi there! Opowiedz mi krótką ciekawostkę o Pythonie"
    await agent.run(prompt)

if __name__ == "__main__":
    asyncio.run(main())