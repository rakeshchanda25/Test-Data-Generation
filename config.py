"""
config.py

Central place for paths, model config, the shared get_agent() helper, and
logging - same shape as ../POC/config.py, reused deliberately for
consistency across the two Andromeda-based projects in this repo.
"""

import logging
import os

from andromeda.config import AgentConfig, ModelConfig
from andromeda.core.agent import Agent

########################## PATHS ########################
# Resolved relative to this file, not hardcoded to one machine.

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PATH_OUTPUT = os.path.join(BASE_DIR, "Output")

os.makedirs(PATH_OUTPUT, exist_ok=True)

LOG_PATH = os.path.join(PATH_OUTPUT, "claimdocgen.log")

########################## LOGGING ########################

def _configure_logging() -> logging.Logger:
    log = logging.getLogger("claim_doc_gen")
    if log.handlers:  # config.py can be imported more than once per process
        return log
    log.setLevel(logging.INFO)

    file_handler = logging.FileHandler(LOG_PATH, encoding="utf-8")
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    )
    log.addHandler(file_handler)
    return log


logger = _configure_logging()

########################## LLM / AGENT ########################

GEN_MODEL = "gpt-oss:20b"
PROVIDER = "litellm"

MAX_COUNT_PER_REQUEST = 5     # sanity cap on how many PDFs one request can generate
MAX_CONCURRENT_GENERATIONS = 4  # caps concurrent LLM calls against a local Ollama instance


def get_agent(name: str, prompt: str, response_format=None, model_name: str = GEN_MODEL) -> Agent:
    return Agent(
        AgentConfig(
            name=name,
            model=ModelConfig(name=model_name, provider=PROVIDER, temperature=0.7),
            prompt=prompt,
            response_format=response_format,
        )
    )
