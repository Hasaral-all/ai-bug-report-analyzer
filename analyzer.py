from typing import Literal

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, Field

from prompts import ANALYZE_PROMPT

load_dotenv()


class BugAnalysis(BaseModel):
    category: Literal["Functional", "UI", "Performance", "Security", "Other"]
    severity: Literal["Critical", "High", "Medium", "Low"]
    test_cases: list[str]
    quality_score: int = Field(description=(
        "0 to 10: how complete the bug report is (what happened, where, "
        "steps to reproduce, expected and actual result)"))


def analyze_bug(bug_report):
    client = genai.Client(http_options={"api_version": "v1beta"})
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=ANALYZE_PROMPT.format(bug_report=bug_report),
        config={"response_mime_type": "application/json", "response_schema": BugAnalysis},
    )
    return response.parsed.model_dump()
