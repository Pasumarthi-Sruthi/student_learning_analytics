from typing import List, Literal

from pydantic import BaseModel, Field, field_validator


class GeneratedMCQ(BaseModel):
    question_text: str = Field(min_length=8)
    option_a: str = Field(min_length=1)
    option_b: str = Field(min_length=1)
    option_c: str = Field(min_length=1)
    option_d: str = Field(min_length=1)
    correct_option: Literal["A", "B", "C", "D"]
    explanation: str = Field(default="")

    @field_validator("correct_option", mode="before")
    @classmethod
    def normalize_option(cls, value):
        if isinstance(value, str):
            v = value.strip().upper()
            if v in ("A", "B", "C", "D"):
                return v
            if v.startswith("OPTION "):
                letter = v.replace("OPTION ", "").strip()
                if letter in ("A", "B", "C", "D"):
                    return letter
        return value

    def has_distinct_options(self) -> bool:
        opts = [
            self.option_a.strip().lower(),
            self.option_b.strip().lower(),
            self.option_c.strip().lower(),
            self.option_d.strip().lower(),
        ]
        return len(set(opts)) == 4


class GeneratedMCQBatch(BaseModel):
    questions: List[GeneratedMCQ]
