"""Request and response shapes, validated by pydantic."""

import re
from datetime import date as date_type

from pydantic import BaseModel, Field, field_validator

MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def check_month(value: str) -> str:
    if not MONTH_PATTERN.match(value):
        raise ValueError("month must look like YYYY-MM, for example 2026-12")
    return value


class ExpenseIn(BaseModel):
    amount: float = Field(gt=0, description="Amount spent, must be positive")
    category: str = Field(min_length=1, max_length=50)
    description: str = Field(default="", max_length=200)
    date: date_type

    @field_validator("category")
    @classmethod
    def clean_category(cls, value: str) -> str:
        value = value.strip().lower()
        if not value:
            raise ValueError("category cannot be blank")
        return value

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str) -> str:
        return value.strip()


class ExpenseOut(ExpenseIn):
    id: int


class BudgetIn(BaseModel):
    category: str = Field(min_length=1, max_length=50)
    month: str
    amount: float = Field(gt=0, description="Monthly budget for this category")

    @field_validator("category")
    @classmethod
    def clean_category(cls, value: str) -> str:
        value = value.strip().lower()
        if not value:
            raise ValueError("category cannot be blank")
        return value

    @field_validator("month")
    @classmethod
    def clean_month(cls, value: str) -> str:
        return check_month(value.strip())


class BudgetOut(BudgetIn):
    id: int
    spent: float
    remaining: float
