import json
import re
import sys
import asyncio
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, field_validator, ValidationError
from openai import AsyncOpenAI

from config.logger import get_logger
from config.settings import settings
from tools import load_notes, get_client
from prompts import load_system_prompt

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# 4.1  FilesystemData Pydantic model
# ---------------------------------------------------------------------------

SLUG_RE = re.compile(r'^[a-z0-9_]+$')


class FilesystemData(BaseModel):
    """Validated data model for filesystem construction.
    
    Fields:
        cities: dict[city_slug, dict[good_slug, quantity]]
        persons: dict[person_slug, city_slug]
        goods: dict[good_slug, list[city_slug]]
    """
    cities: dict[str, dict[str, int]]
    persons: dict[str, str]
    goods: dict[str, list[str]]

    @field_validator('cities', 'persons', 'goods', mode='before')
    @classmethod
    def validate_slug_keys(cls, v):
        """Ensure all top-level keys are valid slugs."""
        if not isinstance(v, dict):
            raise ValueError(f"Expected dict, got {type(v)}")
        for key in v:
            if not SLUG_RE.match(key):
                raise ValueError(f"Invalid slug key: {key!r}")
        return v

    @field_validator('cities')
    @classmethod
    def validate_cities(cls, v):
        """Ensure all good slugs are valid and quantities are positive."""
        for city_slug, goods_dict in v.items():
            if not isinstance(goods_dict, dict):
                raise ValueError(f"City {city_slug!r} goods must be a dict")
            for good_slug, quantity in goods_dict.items():
                if not SLUG_RE.match(good_slug):
                    raise ValueError(f"Invalid good slug: {good_slug!r} in city {city_slug!r}")
                if not isinstance(quantity, int) or quantity <= 0:
                    raise ValueError(
                        f"Quantity must be a positive integer, got {quantity} "
                        f"for {good_slug!r} in {city_slug!r}"
                    )
        return v


# ---------------------------------------------------------------------------
# 4.5  Builder
# ---------------------------------------------------------------------------

class Builder:
    """Deterministic filesystem action builder."""

    @staticmethod
    def build(data: FilesystemData) -> list[dict]:
        """Build the complete action list from FilesystemData.
        
        Order: reset → createDirectory x3 → city files → person files → good files → done
        All groups are sorted by key for determinism.
        """
        actions: list[dict] = []

        # 1. Reset
        actions.append({"action": "reset"})

        # 2. Create three directories
        actions.append({"action": "createDirectory", "path": "/miasta"})
        actions.append({"action": "createDirectory", "path": "/osoby"})
        actions.append({"action": "createDirectory", "path": "/towary"})

        # 3. City files (sorted by city_slug)
        for city_slug in sorted(data.cities.keys()):
            content = json.dumps(data.cities[city_slug])
            actions.append({
                "action": "createFile",
                "path": f"/miasta/{city_slug}",
                "content": content
            })

        # 4. Person files (sorted by person_slug)
        for person_slug in sorted(data.persons.keys()):
            city_slug = data.persons[person_slug]
            # Display name: replace underscores with spaces, title-case
            display_name = person_slug.replace("_", " ").title()
            content = f"[{display_name}](/miasta/{city_slug})"
            actions.append({
                "action": "createFile",
                "path": f"/osoby/{person_slug}",
                "content": content
            })

        # 5. Good files (sorted by good_slug)
        for good_slug in sorted(data.goods.keys()):
            # Sort cities for determinism
            city_links = [
                f"[{city}](/miasta/{city})"
                for city in sorted(data.goods[good_slug])
            ]
            content = "\n".join(city_links)
            actions.append({
                "action": "createFile",
                "path": f"/towary/{good_slug}",
                "content": content
            })

        # 6. Done is NOT allowed in batch mode (Req API help)
        # We handle it separately in Agent.run
        return actions


# ---------------------------------------------------------------------------
# 4.9  Extractor
# ---------------------------------------------------------------------------

class Extractor:
    """LLM-based structured data extractor."""

    def __init__(self, client: AsyncOpenAI, model: str, system_prompt: str):
        self.client = client
        self.model = model
        self.system_prompt = system_prompt

    async def extract(self, notes: str) -> FilesystemData:
        """Extract structured FilesystemData from unstructured notes.
        
        Args:
            notes: Concatenated content of the three notes files.
        
        Returns:
            Validated FilesystemData instance.
        
        Raises:
            ValueError: If LLM response is invalid or fails validation.
        """
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": notes}
                ],
                response_format={"type": "json_object"},
                temperature=0.0
            )

            content = response.choices[0].message.content
            if not content:
                raise ValueError("Empty response from LLM")

            # Parse JSON
            parsed = json.loads(content)

            # Validate with Pydantic
            return FilesystemData(**parsed)

        except json.JSONDecodeError as e:
            raise ValueError(f"LLM returned invalid JSON: {e}")
        except ValidationError as e:
            raise ValueError(f"LLM response failed validation: {e}")


# ---------------------------------------------------------------------------
# 4.12  Agent
# ---------------------------------------------------------------------------

class Agent:
    """Main agent orchestrator (Singleton)."""

    def __init__(self):
        self.client = AsyncOpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=settings.openrouter_api_key
        )

    async def run(self) -> dict:
        """Execute the complete pipeline: load → extract → build → submit.
        
        Returns:
            dict with status="success" and response from API.
        
        Raises:
            Any exception from pipeline steps (logged and re-raised).
        """
        try:
            # 1. Load notes
            notes_dir = Path(__file__).parent / "natan_notes"
            logger.info(f"Loading notes from {notes_dir}")
            notes = load_notes(notes_dir)

            # 2. Load system prompt
            system_prompt = load_system_prompt()

            # 3. Extract structured data
            logger.info("Extracting structured data from notes")
            extractor = Extractor(self.client, settings.model, system_prompt)
            data = await extractor.extract(notes)

            # Log extracted data (Req 9.1)
            logger.info("Extracted: %s", data.model_dump_json())

            # 4. Build action list
            actions = Builder.build(data)

            # Log action count (Req 9.2)
            logger.info("Submitting %d actions", len(actions))

            # 5. Submit batch to API
            batch_result = await get_client().batch(actions)
            logger.info("Batch result: %s", batch_result)

            # 6. Finalize with done
            logger.info("Finalizing task with 'done'")
            result = await get_client().call("done")

            return {"status": "success", "response": result}

        except Exception as e:
            logger.error(f"Agent.run failed: {e}", exc_info=True)
            raise


# ---------------------------------------------------------------------------
# Singleton factory
# ---------------------------------------------------------------------------

_agent_instance: Optional[Agent] = None


def get_agent() -> Agent:
    """Get the singleton Agent instance."""
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = Agent()
    return _agent_instance
